/**
 * Storyforge Director — duration-tiered, craft-heavy prompt module for the
 * Cloudflare Worker control plane.
 *
 * Ported from the local `storyforge` skill (.opencode/skills/storyforge):
 *   - word budget = duration_seconds * 2.55 (153 wpm documentary voice)
 *   - 4-act structure: cold open ~15% / setup ~25% / paradox ~40% / callback ~20%
 *   - prose craft rules (short beats, no stacked stats, TTS-safe numerals, ...)
 *   - shot rules: max 5s hold, camera move on every non-card shot, chapter cards
 *   - 8-dimension self-check rubric with one rewrite pass below 8.0
 *
 * Tiers:
 *   short   <= 120s   single-pass full plan
 *   medium  121-600s  chapter outline -> per-chapter scenes -> assembly
 *   long    601-1200s beat sheet -> chapters (<=180s each) -> scenes -> merge
 *
 * This module only BUILDS prompts. It never calls a model and never fabricates
 * output. Wiring into /api/generate/plan is done in index.ts.
 */

import { buildFullPlanPrompt, type PlanInput, type PromptMessage } from "./prompt-engine";

export const WORDS_PER_SECOND = 2.55; // 153 wpm natural documentary voice
export const MIN_DURATION_S = 30;
export const MAX_DURATION_S = 1200;

export type DurationTier = "short" | "medium" | "long";

export interface WordBudget {
  target: number;
  min: number;
  max: number;
}

export function clampDuration(seconds: number): number {
  if (!Number.isFinite(seconds)) return 60;
  return Math.min(MAX_DURATION_S, Math.max(MIN_DURATION_S, Math.round(seconds)));
}

export function planTier(durationSeconds: number): DurationTier {
  const d = clampDuration(durationSeconds);
  if (d <= 120) return "short";
  if (d <= 600) return "medium";
  return "long";
}

/** Target words = duration * 2.55, allowed range +/-5% (skill table). */
export function wordBudget(durationSeconds: number): WordBudget {
  const target = Math.round(clampDuration(durationSeconds) * WORDS_PER_SECOND);
  return { target, min: Math.round(target * 0.95), max: Math.round(target * 1.05) };
}

/**
 * Scene budget: scenes of ~15-30s for shorts/medium, ~60-180s chapters for long.
 * Chapter cards land at act boundaries (~45-90s apart in shorts, per chapter in long).
 */
export function sceneBudget(durationSeconds: number): {
  scenes_min: number;
  scenes_max: number;
  avg_scene_s: number;
} {
  const d = clampDuration(durationSeconds);
  const avg = d <= 120 ? 15 : d <= 600 ? 20 : 30;
  return {
    scenes_min: Math.max(2, Math.floor(d / (avg * 1.35))),
    scenes_max: Math.max(3, Math.ceil(d / (avg * 0.7))),
    avg_scene_s: avg,
  };
}

export interface ChapterSpec {
  index: number;
  title_hint: string;
  start_s: number;
  end_s: number;
  act: "cold_open" | "setup" | "paradox" | "callback";
  beats: string[];
}

/**
 * 4-act chapter plan. Long tier splits into chapters of <=180s;
 * medium/short keep one chapter per act (skipped when too short to fit).
 */
export function chapterPlan(durationSeconds: number): ChapterSpec[] {
  const d = clampDuration(durationSeconds);
  const shares: Array<{ act: ChapterSpec["act"]; share: number; title: string }> = [
    { act: "cold_open", share: 0.15, title: "Cold open — specific person, date, event" },
    { act: "setup", share: 0.25, title: "Setup — who, what, where, why it matters" },
    { act: "paradox", share: 0.4, title: "Paradox / reveal — the counter-intuitive turn" },
    { act: "callback", share: 0.2, title: "Callback — return to the opening image, new meaning" },
  ];
  const maxChapter = d > 600 ? 180 : d;
  const specs: ChapterSpec[] = [];
  let cursor = 0;
  let idx = 1;
  for (const s of shares) {
    let len = d * s.share;
    // split acts longer than maxChapter into multiple chapters
    while (len > 0.5) {
      const take = Math.min(len, maxChapter);
      const start = cursor;
      const end = cursor + take;
      specs.push({
        index: idx,
        title_hint: take === len ? s.title : `${s.title} (part ${Math.round((len - take) / maxChapter) + 1})`,
        start_s: Math.round(start),
        end_s: Math.round(end),
        act: s.act,
        beats: [],
      });
      cursor = end;
      len -= take;
      idx += 1;
    }
  }
  return specs;
}

/** Craft rules ported from the storyforge skill (Step 7 prose rules). */
export const PROSE_CRAFT_RULES = `Prose craft rules (non-negotiable):
1. Short sentences on the beats. Hook, paradox turn, and callback land in 4-6 words. Average sentence length <= 12 words.
2. Max two stats per sentence. Never stack numbers.
3. One hedge per script max ("may have", "reportedly").
4. Show don't tell. Every claim gets a sensory anchor ("the ink froze in the pen" over "it was cold").
5. No throat-clearing. Cut "it's worth noting", "interestingly", "as mentioned".
6. Numerals spelled as words for TTS ("Nineteen twenty-five", not "1925"). Fish Audio Ethan trips on digits.
7. Sensory specificity at least every 30 seconds: smells, textures, sounds, body positions.
8. The last sentence must work as a thumbnail quote: short, punchy, callback-rich.`;

/** 4-act structure rules ported from the storyforge skill. */
export const ACT_STRUCTURE_RULES = `Four-act structure (invisible, never labelled in narration):
- Cold open (~15% of runtime): a specific person on a specific date doing a specific thing. The first ten words must earn the stop-scroll. NEVER open with "imagine if" or "have you ever wondered".
- Setup (~25%): who, what, where, why it matters. Concrete numbers.
- Paradox / shock (~40%): the counter-intuitive turn. A reveal, not a statement.
- Callback (final ~20%): return to the opening image with new meaning. End on a thumbnail-quote sentence.
Act boundaries are chapter-card opportunities (1.5s title card) roughly every 45-90 seconds in videos under 10 minutes, and at every chapter boundary in longer videos.`;

/** Shot/visual rules ported from the storyforge skill (Step 9). */
export const VISUAL_CRAFT_RULES = `Visual and shot rules:
1. Max hold: 5.0 seconds per shot. If a line needs more, split into two shots with a scene change or camera move.
2. Every non-card shot MUST have a camera move. Camera options (use exactly these names): push_in, pull_back, pan_left, pan_right, rotate_cw, rotate_ccw, orbit, zoom_punch. Static shots are banned.
3. Average hold: 3-4 seconds. Faster = more energy.
4. Chapter cards (1.5s, black background, typed title) at every act/chapter boundary.
5. Lower third (name + role) the first time each named person appears.
6. Final shot: polaroid-style ending frame on the last line.
7. Aspect ratio framing: 16:9 = horizontal composition, safe margins for YouTube UI; 9:16 = vertical, subject centered, text inside middle 80% so captions never clip.
8. One accent color only (e.g. accent red) for circles, stamps, key labels — everything else muted.`;

const DIRECTOR_SYSTEM = `You are the Storyforge Director: a senior documentary script supervisor and prompt engineer.
Return ONLY valid JSON. No markdown fences, no commentary.
Ground every claim in the user input. Do not invent statistics, quotes, or citations; label uncertain claims as VERIFY.
Follow every rule in the PROSE/ACT/VISUAL sections exactly — they are hard constraints, not suggestions.`;

function durationBlock(input: {
  idea: string;
  duration_seconds?: number;
  category?: string;
  style_mode?: string;
  aspect_ratio?: string;
  reference_notes?: string;
  language?: string;
  platform?: string;
  tone?: string;
}): string {
  const d = clampDuration(input.duration_seconds ?? 60);
  const wb = wordBudget(d);
  const sb = sceneBudget(d);
  const tier = planTier(d);
  const chapters = chapterPlan(d);
  return JSON.stringify(
    {
      idea: input.idea,
      duration_seconds: d,
      duration_tier: tier,
      word_budget: wb,
      scene_budget: sb,
      chapter_plan: chapters.map((c) => ({
        index: c.index,
        act: c.act,
        title_hint: c.title_hint,
        start_s: c.start_s,
        end_s: c.end_s,
      })),
      category: input.category || "documentary",
      style_mode: input.style_mode || "dynamic",
      aspect_ratio: input.aspect_ratio || "16:9",
      reference_notes: input.reference_notes || "",
      language: input.language || "English",
      platform: input.platform || "youtube",
      tone: input.tone || "clear, engaging, credible",
    },
    null,
    2,
  );
}

export interface DirectorInput {
  idea: string;
  duration_seconds?: number;
  category?: string;
  template_variant?: string;
  style_mode?: string;
  reference_notes?: string;
  aspect_ratio?: string;
  language?: string;
  platform?: string;
  tone?: string;
  voiceover?: { language?: string; provider?: string; voice?: string };
}

/** Stage 1 — beat sheet / chapter outline (medium + long tiers). */
export function buildBeatSheetPrompt(input: DirectorInput): PromptMessage[] {
  const d = clampDuration(input.duration_seconds ?? 60);
  return [
    { role: "system", content: DIRECTOR_SYSTEM },
    {
      role: "user",
      content: `Stage: Beat sheet and chapter outline.
${ACT_STRUCTURE_RULES}

Input:
${durationBlock(input)}

Return JSON with keys:
- chapters: array of {index, act, title, start_s, end_s, purpose, key_beats (3-6 short strings), verify_items[]}
- hook_directions: 3 candidate cold-open hooks (each <= 15 words)
- total_word_budget: number
- assumptions: string[]

Rules: chapters must cover 0..duration_seconds contiguously; durations must sum to duration_seconds (±2s); every chapter maps to exactly one act; no narration prose yet — beats only.`,
    },
  ];
}

/** Stage 2 — scenes for ONE chapter (keeps each LLM call inside output limits). */
export function buildChapterScenesPrompt(
  input: DirectorInput,
  chapter: ChapterSpec,
  priorChapterTitles: string[],
): PromptMessage[] {
  const d = clampDuration(input.duration_seconds ?? 60);
  const wb = wordBudget(chapter.end_s - chapter.start_s);
  return [
    { role: "system", content: DIRECTOR_SYSTEM },
    {
      role: "user",
      content: `Stage: Scene breakdown for chapter ${chapter.index} only.
${PROSE_CRAFT_RULES}
${VISUAL_CRAFT_RULES}

Input:
${durationBlock(input)}

This chapter:
${JSON.stringify(
  {
    index: chapter.index,
    act: chapter.act,
    title_hint: chapter.title_hint,
    start_s: chapter.start_s,
    end_s: chapter.end_s,
    duration_s: chapter.end_s - chapter.start_s,
    word_budget: wb,
    beats: chapter.beats,
    previous_chapters: priorChapterTitles,
  },
  null,
  2,
)}

Return JSON with keys: scenes (array), chapter_word_count (number).
Each scene: {id ("ch${chapter.index}_s01"), index, title, duration_seconds, narration, visual_prompt, image_prompt, motion_camera (one of: push_in, pull_back, pan_left, pan_right, rotate_cw, rotate_ccw, orbit, zoom_punch), sfx_music_cue, on_screen_text, voiceover_notes, is_chapter_card (boolean)}.
Rules: scene durations sum to this chapter's duration (±2s); narration words sum within this chapter's word budget; no back-to-back scenes share the same camera move; chapter cards are 1.5s with is_chapter_card=true; narration for the first scene must be the cold-open hook if chapter.act=cold_open; narration for the last scene of the final chapter must be a callback/thumbnail-quote line.`,
    },
  ];
}

/** Stage 3 — final assembly of chapter scenes into a full ContentPlan. */
export function buildAssemblyPrompt(input: DirectorInput, chapterScenesJson: string): PromptMessage[] {
  const d = clampDuration(input.duration_seconds ?? 60);
  const wb = wordBudget(d);
  return [
    { role: "system", content: DIRECTOR_SYSTEM },
    {
      role: "user",
      content: `Stage: Final assembly.
Merge the per-chapter scenes below into ONE production-ready ContentPlan (strict JSON).
${PROSE_CRAFT_RULES}
${ACT_STRUCTURE_RULES}
${VISUAL_CRAFT_RULES}

Input:
${durationBlock(input)}

Word budget for whole video: ${wb.target} (allowed ${wb.min}-${wb.max}).

Per-chapter scenes:
${chapterScenesJson}

Required top-level keys: idea_summary, angle, target_audience, hook, title_options (3-7), thumbnail_prompt, script (full narration joined in order), scenes (renumbered sequentially 1..N with global ids scene_01..), seo {title, description, tags, hashtags, chapters[{time,title}]}, voiceover_script, music_sfx_notes, captions, generation_meta {duration_tier, word_budget, word_count, chapter_count, assumptions[], verify_items[], provider_agnostic: true, self_check}.
Rules: scene durations must sum to ${d} (±3s); script word count within ${wb.min}-${wb.max}; seo.chapters align with chapter boundaries; titles respect platform limits (youtube <= 100 chars); output ONLY JSON.`,
    },
  ];
}

/** Self-check rubric (skill Step 7) — score, then one rewrite pass if avg < 8.0. */
export function buildSelfCheckPrompt(planJson: string): PromptMessage[] {
  return [
    { role: "system", content: DIRECTOR_SYSTEM },
    {
      role: "user",
      content: `Stage: Self-check rubric.
Score this ContentPlan 1-10 on each dimension:
1. Hook lands in first ten words (specific dated incident)
2. Average sentence length <= 12 words
3. No stacked stats, max one hedge
4. At least one sensory detail per 30 seconds
5. Callback ending works as a thumbnail quote
6. Word count within the plan's word_budget
7. Every scene has a named camera move; no shot exceeds 5.0s
8. Numerals spelled for TTS; no digits in narration

Plan:
${planJson}

Return JSON: {scores: {dim1..dim8}, avg: number, lowest_dims: string[], rewrite_required: boolean, fixes: string[]}.
rewrite_required = avg < 8.0. If rewrite_required, list concrete fixes only — do not rewrite the plan yourself.`,
    },
  ];
}

/**
 * Plan mode selector for /api/generate/plan.
 * short  -> single-pass (existing full plan prompt, enhanced with craft rules)
 * medium -> beat sheet -> per-chapter scenes -> assembly -> self-check
 * long   -> same as medium with <=180s chapters (chapterPlan already splits)
 */
export function planMode(durationSeconds: number): {
  tier: DurationTier;
  stages: string[];
  estimated_llm_calls: number;
} {
  const tier = planTier(durationSeconds);
  const chapters = chapterPlan(clampDuration(durationSeconds)).length;
  if (tier === "short") {
    return { tier, stages: ["full_plan", "self_check"], estimated_llm_calls: 2 };
  }
  return {
    tier,
    stages: ["beat_sheet", "chapter_scenes xN", "assembly", "self_check"],
    estimated_llm_calls: 2 + chapters,
  };
}

// ---------------------------------------------------------------------------
// Orchestrator — runs the tiered pipeline through an injected LLM call.
// This module never talks to a provider directly; index.ts wires generateJSON.
// ---------------------------------------------------------------------------

export interface DirectorCallOptions {
  maxTokens?: number;
  temperature?: number;
}

export interface DirectorAIInfo {
  provider: string;
  model: string;
  baseUrl?: string;
}

export type DirectorCall = <T>(
  messages: PromptMessage[],
  opts?: DirectorCallOptions,
) => Promise<{ data: T; ai: DirectorAIInfo }>;

export interface DirectorProgress {
  onProgress?: (stage: string, partialPlan: Record<string, unknown>) => Promise<void> | void;
}

export interface DirectorRunResult {
  plan: Record<string, unknown>;
  ai: DirectorAIInfo | null;
  duration_tier: DurationTier;
  stages_run: string[];
  llm_calls: number;
  self_check: Record<string, unknown> | null;
  fallback_used: string | null;
  errors: string[];
}

/**
 * LLM call that tolerates credit/quota limits on max_tokens.
 * Providers like OpenRouter reject a request whose max_tokens exceeds the
 * remaining credit allowance ("402 ... can only afford N tokens"). Retrying with
 * a smaller budget succeeds instead of failing the whole plan.
 */
async function callBudgeted<T>(
  call: DirectorCall,
  messages: PromptMessage[],
  opts: DirectorCallOptions = {},
): Promise<{ data: T; ai: DirectorAIInfo }> {
  try {
    return await call<T>(messages, opts);
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    const creditLimited = /402|more credits|fewer max_tokens|can only afford|insufficient/i.test(msg);
    if (!creditLimited) throw err;
    const requested = opts.maxTokens ?? 4000;
    // Prefer the exact allowance if the provider reported it.
    const afford = msg.match(/can only afford\s+(\d+)/i);
    let next = afford ? Math.floor(Number(afford[1]) * 0.9) : Math.floor(requested * 0.5);
    if (!Number.isFinite(next) || next <= 0) next = Math.floor(requested * 0.5);
    next = Math.max(1024, Math.min(next, requested - 1));
    if (requested <= 1024) throw err;
    return call<T>(messages, { ...opts, maxTokens: next });
  }
}

function toPlanInput(input: DirectorInput): PlanInput {
  return {
    idea: input.idea,
    duration: `${Math.round(clampDuration(input.duration_seconds ?? 60))} seconds`,
    platform: input.platform,
    tone: input.tone,
    language: input.language,
  };
}

/** Single-pass prompt = existing full-plan prompt + director craft rules + budgets. */
export function buildEnhancedFullPlanPrompt(input: DirectorInput): PromptMessage[] {
  const base = buildFullPlanPrompt(toPlanInput(input));
  const d = clampDuration(input.duration_seconds ?? 60);
  const wb = wordBudget(d);
  const sb = sceneBudget(d);
  const rules = `${PROSE_CRAFT_RULES}

${ACT_STRUCTURE_RULES}

${VISUAL_CRAFT_RULES}

Hard budgets:
- Word budget for narration: ${wb.target} (allowed ${wb.min}-${wb.max})
- Scene budget: ${sb.scenes_min}-${sb.scenes_max} scenes, ~${sb.avg_scene_s}s average each
- Duration tier: ${planTier(d)} (${d}s)
- scene durations must sum to ${d} (±3s)`;
  const last = base[base.length - 1];
  return [...base.slice(0, -1), { ...last, content: `${last.content}\n\n${rules}` }];
}

async function bestEffortSelfCheck(
  call: DirectorCall,
  plan: Record<string, unknown>,
  llm: { count: number },
  stages: string[],
  errors: string[],
): Promise<Record<string, unknown> | null> {
  try {
    const { data } = await callBudgeted<Record<string, unknown>>(
      call,
      buildSelfCheckPrompt(JSON.stringify(plan).slice(0, 60000)),
      { maxTokens: 1500, temperature: 0.2 },
    );
    llm.count += 1;
    stages.push("self_check");
    return data;
  } catch (err) {
    errors.push(`self_check_failed: ${err instanceof Error ? err.message : String(err)}`);
    return null;
  }
}

/**
 * Run the duration-tiered plan generation.
 * short  -> enhanced single-pass + self-check
 * medium/long -> beat sheet -> per-chapter scenes -> assembly + self-check;
 *                any stage failure falls back to enhanced single-pass once.
 */
export async function runDirector(
  input: DirectorInput,
  call: DirectorCall,
  progress: DirectorProgress = {},
): Promise<DirectorRunResult> {
  const d = clampDuration(input.duration_seconds ?? 60);
  const tier = planTier(d);
  const stages: string[] = [];
  const errors: string[] = [];
  const llm = { count: 0 };
  let ai: DirectorAIInfo | null = null;

  const singlePass = async (): Promise<Record<string, unknown>> => {
    const { data, ai: a } = await callBudgeted<Record<string, unknown>>(call, buildEnhancedFullPlanPrompt(input), {
      maxTokens: 4000,
      temperature: 0.7,
    });
    llm.count += 1;
    ai = a;
    return data;
  };

  let plan: Record<string, unknown> | null = null;
  let fallback: string | null = null;

  if (tier === "short") {
    plan = await singlePass();
    stages.push("full_plan");
    await progress.onProgress?.("full_plan", plan);
  } else {
    try {
      // Stage 1 — beat sheet
      const beat = await callBudgeted<Record<string, unknown>>(call, buildBeatSheetPrompt(input), {
        maxTokens: 3000,
        temperature: 0.7,
      });
      llm.count += 1;
      ai = beat.ai;
      stages.push("beat_sheet");
      await progress.onProgress?.("beat_sheet", beat.data);

      // Deterministic chapter timing; enrich titles/beats from the beat sheet.
      const beatChapters = Array.isArray(beat.data.chapters) ? (beat.data.chapters as any[]) : [];
      const chapters = chapterPlan(d).map((ch, i) => ({
        ...ch,
        title_hint: typeof beatChapters[i]?.title === "string" ? beatChapters[i].title : ch.title_hint,
        beats: Array.isArray(beatChapters[i]?.key_beats) ? beatChapters[i].key_beats : [],
      }));

      // Stage 2 — scenes per chapter (keeps every LLM call small)
      const priorTitles: string[] = [];
      const chapterPayload: Array<Record<string, unknown>> = [];
      for (const ch of chapters) {
        const { data, ai: a } = await callBudgeted<Record<string, unknown>>(
          call,
          buildChapterScenesPrompt(input, ch, priorTitles),
          { maxTokens: 5000, temperature: 0.7 },
        );
        llm.count += 1;
        ai = a;
        stages.push(`chapter_${ch.index}`);
        chapterPayload.push({
          chapter: {
            index: ch.index,
            act: ch.act,
            title: ch.title_hint,
            start_s: ch.start_s,
            end_s: ch.end_s,
            beats: ch.beats,
          },
          scenes: Array.isArray(data.scenes) ? data.scenes : [],
        });
        priorTitles.push(ch.title_hint);
        await progress.onProgress?.(`chapter_${ch.index}`, {
          partial_chapters: chapterPayload,
        });
      }

      // Stage 3 — assembly
      const asm = await callBudgeted<Record<string, unknown>>(
        call,
        buildAssemblyPrompt(input, JSON.stringify(chapterPayload)),
        { maxTokens: tier === "long" ? 16000 : 10000, temperature: 0.6 },
      );
      llm.count += 1;
      ai = asm.ai;
      stages.push("assembly");
      plan = asm.data;
      await progress.onProgress?.("assembly", plan);
    } catch (err) {
      errors.push(`hierarchical_failed: ${err instanceof Error ? err.message : String(err)}`);
      fallback = "enhanced_single_pass";
      plan = await singlePass();
      stages.push("fallback_full_plan");
      await progress.onProgress?.("fallback_full_plan", plan);
    }
  }

  if (!plan) throw new Error("Director produced no plan");

  const selfCheck = await bestEffortSelfCheck(call, plan, llm, stages, errors);

  return {
    plan,
    ai,
    duration_tier: tier,
    stages_run: stages,
    llm_calls: llm.count,
    self_check: selfCheck,
    fallback_used: fallback,
    errors,
  };
}
