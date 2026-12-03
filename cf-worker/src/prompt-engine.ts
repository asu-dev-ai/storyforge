import type { VoiceoverConfig } from "./types";

export interface PromptMessage {
  role: "system" | "user";
  content: string;
}

export interface PlanInput {
  idea: string;
  audience?: string;
  duration?: string;
  /** Target runtime in seconds (clamped 30..1200 by the API). */
  duration_seconds?: number;
  /** history | technology | business_finance | science | biography | free text. */
  category?: string;
  template_variant?: string;
  style_mode?: "reference" | "dynamic";
  reference_notes?: string;
  aspect_ratio?: "16:9" | "9:16";
  voiceover?: VoiceoverConfig;
  platform?: string;
  tone?: string;
  language?: string;
  seo_language?: string;
  goal?: string;
  brand?: string;
  callToAction?: string;
  extraInstructions?: string;
}

function clean(value: unknown): string {
  return typeof value === "string" ? value.trim() : "";
}

/* ------------------------------------------------------------------ */
/* Guidance helpers: duration -> scene/chapter budget, category/style   */
/* -> visual language, platform -> SEO limits.                          */
/* ------------------------------------------------------------------ */

/** ~1 scene per 15-30s: returns {min,max,target} scene counts for a runtime. */
export function sceneBudgetFor(durationSeconds: number): { min: number; max: number; target: number } {
  const d = Number.isFinite(durationSeconds) && durationSeconds > 0 ? Math.round(durationSeconds) : 60;
  const min = Math.max(1, Math.ceil(d / 30));
  const max = Math.max(min, Math.ceil(d / 15));
  const target = Math.max(1, Math.ceil(d / 20));
  return { min, max, target: Math.min(target, max) };
}

/** Chapter guidance: 1 chapter per ~2 minutes (short videos get 1-2). */
export function chapterBudgetFor(durationSeconds: number): number {
  const d = Number.isFinite(durationSeconds) && durationSeconds > 0 ? Math.round(durationSeconds) : 60;
  return Math.max(1, Math.ceil(d / 120));
}

/** Framing/composition instructions injected into visual + image prompts. */
export function aspectGuidance(aspectRatio: string | undefined): string {
  if (aspectRatio === "9:16") {
    return "vertical 9:16 framing: compose for a tall frame, subject centered with headroom, critical action in the middle 80% of the height (top/bottom UI safe areas), text large and centered, no landscape-only compositions";
  }
  return "horizontal 16:9 framing: compose for a wide frame, subject off-center on thirds where natural, negative space for title/lower-thirds, no portrait-only compositions";
}

/** Category -> visual language hints for image/scene prompts. */
export function categoryVisualLanguage(category: string | undefined): string {
  switch ((category || "").toLowerCase()) {
    case "history":
      return "archival documentary look: period-accurate detail, muted/sepia palette, maps, documents and artifacts as visual anchors";
    case "technology":
      return "clean tech look: crisp UI mockups, circuitry/glass surfaces, cool blue-teal accents, macro hardware shots";
    case "business_finance":
      return "business look: charts and dashboards as motion graphics, office/boardroom b-roll, restrained corporate palette";
    case "science":
      return "science look: lab and field footage, diagrams and labeled visuals, macro/nature detail, accurate depictions";
    case "biography":
      return "biography look: portrait-led framing, personal artifacts and locations, warm natural light, timeline visuals";
    default:
      return "documentary look: real-world b-roll grounded in the idea, consistent grade across scenes, one accent color";
  }
}

/** style_mode -> style adherence instructions. */
export function styleModeGuidance(styleMode: string | undefined, referenceNotes: string | undefined): string {
  if (styleMode === "reference") {
    const notes = clean(referenceNotes);
    return `reference style mode: match the reference look${notes ? ` described as: "${notes}"` : " (reference notes were not provided — infer a coherent look from the idea and state the assumption in generation_meta)"}; keep palette, framing and grade consistent across every scene`;
  }
  return "dynamic style mode: choose the most fitting look per scene, but keep a consistent grade and accent color across the plan";
}

export interface SeoLimits {
  platform: "youtube" | "instagram" | "tiktok";
  title_max: number;
  description_max: number;
  hashtag_min: number;
  hashtag_max: number;
  chapters: boolean;
}

/** Platform -> SEO package limits (title/description/hashtag counts/chapters). */
export function seoLimitsFor(platform: string | undefined): SeoLimits {
  const p = clean(platform).toLowerCase();
  if (p.includes("instagram")) {
    return { platform: "instagram", title_max: 150, description_max: 2200, hashtag_min: 8, hashtag_max: 15, chapters: false };
  }
  if (p.includes("tiktok")) {
    return { platform: "tiktok", title_max: 150, description_max: 1500, hashtag_min: 3, hashtag_max: 6, chapters: false };
  }
  return { platform: "youtube", title_max: 100, description_max: 5000, hashtag_min: 10, hashtag_max: 15, chapters: true };
}

/** Platform -> SEO package guidance text injected into prompts. */
export function platformSeoGuidance(platform: string | undefined): string {
  const l = seoLimitsFor(platform);
  const chapterPart = l.chapters
    ? "seo.chapters aligned with scene boundaries"
    : "no chapters (use captions instead)";
  const tagPart = l.platform === "youtube" ? "10-15 tags" : `${l.hashtag_min}-${l.hashtag_max} hashtags`;
  return `platform=${l.platform === "youtube" ? "YouTube (default)" : l.platform}: seo.title <= ${l.title_max} chars, seo.description <= ${l.description_max} chars${l.platform === "youtube" ? " (first 150 chars must stand alone)" : ""}, ${tagPart}, ${chapterPart}, language follows seo_language`;
}

/** Voiceover block: chosen voice/provider/language + availability status. */
export function voiceoverGuidance(voiceover: VoiceoverConfig | undefined): string {
  const vo = voiceover;
  if (!vo) {
    return "voiceover: default English via fish-audio (voice Ethan, model s2.1-pro-free) — write voiceover_script for that voice";
  }
  if (vo.status === "coming_soon") {
    return `voiceover: language=${vo.language} is marked coming_soon — do NOT claim audio was generated; still write voiceover_script and scene narration in the ${vo.language} language, and note in generation_meta that synthesis is pending`;
  }
  return `voiceover: language=${vo.language}, provider=${vo.provider || "fish-audio"}, voice=${vo.voice || "Ethan"}, model=${vo.model || "s2.1-pro-free"} — write voiceover_script and scene narration in ${vo.language} for that voice`;
}

function inputBlock(input: PlanInput): string {
  const durationSeconds = input.duration_seconds;
  const budget = sceneBudgetFor(durationSeconds ?? 60);
  return JSON.stringify(
    {
      idea: clean(input.idea),
      audience: clean(input.audience) || "general audience",
      duration: clean(input.duration) || (durationSeconds ? `${durationSeconds} seconds` : "60 seconds"),
      duration_seconds: durationSeconds ?? 60,
      scene_budget: { min: budget.min, max: budget.max, target: budget.target, rule: "~1 scene per 15-30s" },
      chapter_budget: chapterBudgetFor(durationSeconds ?? 60),
      category: clean(input.category) || "documentary (generic)",
      template_variant: clean(input.template_variant) || "",
      style_mode: input.style_mode || "dynamic",
      reference_notes: clean(input.reference_notes) || "",
      aspect_ratio: input.aspect_ratio || "16:9",
      voiceover: input.voiceover || { language: "en", provider: "fish-audio", voice: "Ethan", status: "available" },
      platform: clean(input.platform) || "YouTube",
      tone: clean(input.tone) || "clear, engaging, credible",
      language: clean(input.language) || "English",
      seo_language: clean(input.seo_language) || clean(input.language) || "English",
      goal: clean(input.goal) || "educate and retain viewers",
      brand: clean(input.brand) || "",
      call_to_action: clean(input.callToAction) || "",
      extra_instructions: clean(input.extraInstructions) || "",
    },
    null,
    2,
  );
}

const SYSTEM_JSON = `You are a senior prompt-engineering and video content planning system.
Return ONLY valid JSON. Do not wrap in markdown fences. Do not include commentary.
All strings must be grounded in the user input; do not invent facts, statistics, quotes, or citations.
If research is uncertain, state assumptions in the output fields (e.g., idea_summary/angle/generation_meta assumptions) rather than fabricating sources.`;

export const CONTENT_PLAN_SCHEMA = {
  type: "object",
  required: [
    "idea_summary",
    "angle",
    "target_audience",
    "hook",
    "title_options",
    "thumbnail_prompt",
    "script",
    "scenes",
    "seo",
    "voiceover_script",
    "voiceover",
    "aspect_ratio",
    "category",
    "style_mode",
    "duration_seconds",
    "music_sfx_notes",
    "captions",
    "generation_meta",
  ],
  properties: {
    idea_summary: { type: "string" },
    angle: { type: "string" },
    target_audience: { type: "string" },
    hook: { type: "string" },
    title_options: { type: "array", items: { type: "string" }, minItems: 3 },
    thumbnail_prompt: { type: "string" },
    script: { type: "string" },
    duration_seconds: { type: "number", minimum: 30, maximum: 1200 },
    category: { type: "string" },
    style_mode: { type: "string", enum: ["reference", "dynamic"] },
    aspect_ratio: { type: "string", enum: ["16:9", "9:16"] },
    voiceover: {
      type: "object",
      required: ["language", "status"],
      properties: {
        language: { type: "string" },
        provider: { type: "string" },
        voice: { type: "string" },
        reference_id: { type: "string" },
        model: { type: "string" },
        status: { type: "string", enum: ["available", "coming_soon"] },
      },
    },
    scenes: {
      type: "array",
      minItems: 1,
      items: {
        type: "object",
        required: [
          "id",
          "index",
          "title",
          "duration_seconds",
          "narration",
          "visual_prompt",
          "image_prompt",
          "motion_camera",
          "sfx_music_cue",
          "on_screen_text",
        ],
        properties: {
          id: { type: "string" },
          index: { type: "number" },
          title: { type: "string" },
          duration_seconds: { type: "number" },
          narration: { type: "string" },
          visual_prompt: { type: "string" },
          image_prompt: { type: "string" },
          motion_camera: { type: "string" },
          sfx_music_cue: { type: "string" },
          on_screen_text: { type: "string" },
          voiceover_notes: { type: "string" },
        },
      },
    },
    seo: {
      type: "object",
      required: ["title", "description", "tags", "hashtags", "chapters"],
      properties: {
        title: { type: "string" },
        description: { type: "string" },
        tags: { type: "array", items: { type: "string" } },
        hashtags: { type: "array", items: { type: "string" } },
        chapters: {
          type: "array",
          items: {
            type: "object",
            required: ["time", "title"],
            properties: { time: { type: "string" }, title: { type: "string" } },
          },
        },
      },
    },
    voiceover_script: { type: "string" },
    music_sfx_notes: { type: "string" },
    captions: { type: "array", items: { type: "string" } },
    generation_meta: { type: "object" },
  },
} as const;

export function buildIdeaIntakePrompt(input: PlanInput): PromptMessage[] {
  return [
    { role: "system", content: SYSTEM_JSON },
    {
      role: "user",
      content: `Stage: Idea intake.
Normalize the idea into a production brief. Identify missing assumptions and safe defaults.
Input JSON:
${inputBlock(input)}

Return JSON with keys: idea_summary, target_audience, platform, duration, tone, language, goal, assumptions, risks, production_notes.`,
    },
  ];
}

export function buildResearchAnglePrompt(input: PlanInput): PromptMessage[] {
  return [
    { role: "system", content: SYSTEM_JSON },
    {
      role: "user",
      content: `Stage: Research and angle.
Propose a compelling content angle without fabricating external facts. If factual claims need verification, label them as VERIFY.
Input JSON:
${inputBlock(input)}

Return JSON with keys: angle, why_it_works, audience_pain_points, key_points, verify_items, hook_directions.`,
    },
  ];
}

export function buildTitleHookThumbnailPrompt(input: PlanInput): PromptMessage[] {
  return [
    { role: "system", content: SYSTEM_JSON },
    {
      role: "user",
      content: `Stage: Title, hook, and thumbnail.
Create platform-appropriate packaging. Titles should be specific and non-clickbait. Thumbnail prompt should be visual and renderable by an image model.
${platformSeoGuidance(input.platform)}
${aspectGuidance(input.aspect_ratio)}
Input JSON:
${inputBlock(input)}

Return JSON with keys: hook, title_options (3-7), selected_title, thumbnail_prompt, thumbnail_text, ctr_rationale.`,
    },
  ];
}

export function buildFullScriptPrompt(input: PlanInput): PromptMessage[] {
  return [
    { role: "system", content: SYSTEM_JSON },
    {
      role: "user",
      content: `Stage: Full script.
Write a complete spoken script with clear pacing for the requested duration. Include intro hook, body, and outro CTA if appropriate.
${voiceoverGuidance(input.voiceover)}
Input JSON:
${inputBlock(input)}

Return JSON with keys: script, pacing_notes, estimated_word_count, cta.`,
    },
  ];
}

export function buildSceneBreakdownPrompt(input: PlanInput): PromptMessage[] {
  const budget = sceneBudgetFor(input.duration_seconds ?? 60);
  return [
    { role: "system", content: SYSTEM_JSON },
    {
      role: "user",
      content: `Stage: Scene-by-scene breakdown.
Break the script into production-ready scenes. Each scene must be concrete enough for image generation and editing.
Scene budget: ${budget.min}-${budget.max} scenes (target ~${budget.target}; ~1 scene per 15-30s), scene durations must sum to duration_seconds (±5%).
${categoryVisualLanguage(input.category)}
${styleModeGuidance(input.style_mode, input.reference_notes)}
${aspectGuidance(input.aspect_ratio)}
Input JSON:
${inputBlock(input)}

Return JSON with key: scenes (array). Each scene object must include: id, index, title, duration_seconds, narration, visual_prompt, image_prompt, motion_camera, sfx_music_cue, on_screen_text, voiceover_notes.`,
    },
  ];
}

export function buildSeoPackagePrompt(input: PlanInput): PromptMessage[] {
  return [
    { role: "system", content: SYSTEM_JSON },
    {
      role: "user",
      content: `Stage: SEO package.
Create SEO metadata for the target platform. Do not use spammy keyword stuffing. Hashtags should be relevant and moderate.
${platformSeoGuidance(input.platform)}
Write title/description/tags in seo_language (${clean(input.seo_language) || clean(input.language) || "English"}).
Input JSON:
${inputBlock(input)}

Return JSON with keys: seo {title, description, tags, hashtags, chapters[{time,title}]}, keyword_rationale.`,
    },
  ];
}

export function buildVoiceoverPrompt(input: PlanInput): PromptMessage[] {
  return [
    { role: "system", content: SYSTEM_JSON },
    {
      role: "user",
      content: `Stage: Voiceover script.
Produce a clean voiceover script optimized for TTS or human narration. Include pacing markers in text only when useful.
${voiceoverGuidance(input.voiceover)}
Input JSON:
${inputBlock(input)}

Return JSON with keys: voiceover_script, pronunciation_notes, pacing_markers.`,
    },
  ];
}

export function buildFullPlanPrompt(input: PlanInput): PromptMessage[] {
  const budget = sceneBudgetFor(input.duration_seconds ?? 60);
  const durationSeconds = input.duration_seconds ?? 60;
  return [
    { role: "system", content: SYSTEM_JSON },
    {
      role: "user",
      content: `Stage: Final assembly.
Generate a complete, production-ready video content plan as strict JSON. The plan must be model-agnostic and usable by downstream render/asset pipelines.
Input JSON:
${inputBlock(input)}

Required JSON schema (informative):
${JSON.stringify(CONTENT_PLAN_SCHEMA, null, 2)}

Rules:
- Output ONLY JSON matching the required keys.
- title_options: 3-7 strong options.
- scenes: split the full duration into coherent scenes; include every required scene field.
- Scene budget: ${budget.min}-${budget.max} scenes (target ~${budget.target}; ~1 scene per 15-30s).
- scene.id should be stable like "scene_01".
- scene.index starts at 1.
- scene durations must sum to ${durationSeconds}s (±5%); top-level duration_seconds must echo ${durationSeconds}.
- Visual language: ${categoryVisualLanguage(input.category)}
- Style: ${styleModeGuidance(input.style_mode, input.reference_notes)}
- Framing: ${aspectGuidance(input.aspect_ratio)}; every scene's visual_prompt/image_prompt must match this aspect_ratio, and the top-level aspect_ratio must echo "${input.aspect_ratio || "16:9"}".
- Category: echo the input category at top level; style_mode must echo "${input.style_mode || "dynamic"}".
- Voiceover: ${voiceoverGuidance(input.voiceover)} — echo the exact voiceover config (language, provider, voice, reference_id, model, status) at top level.
- SEO: ${platformSeoGuidance(input.platform)}
- seo title/description/tags/hashtags language: ${clean(input.seo_language) || clean(input.language) || "English"}.
- seo.chapters should align with scenes (omit chapters for Instagram/TikTok if not applicable — return an empty array rather than fake timestamps).
- captions should be short, readable lines.
- generation_meta must include assumptions, provider_agnostic=true, and any VERIFY items.
- No markdown, no code fences, no explanations.`,
    },
  ];
}

export function buildSceneAssetPrompt(scene: Record<string, unknown>, input: PlanInput): PromptMessage[] {
  return [
    { role: "system", content: SYSTEM_JSON },
    {
      role: "user",
      content: `Stage: Scene asset generation request.
Create provider-agnostic asset requests for this scene. Do not claim assets were generated. Return prompts/requests only.
Framing: ${aspectGuidance(input.aspect_ratio)} — image_request.aspect_ratio must be "${input.aspect_ratio || "16:9"}".
${voiceoverGuidance(input.voiceover)}
Plan input:
${inputBlock(input)}

Scene JSON:
${JSON.stringify(scene, null, 2)}

Return JSON with keys: scene_id, image_request {prompt, negative_prompt, aspect_ratio, style_notes}, audio_request {voiceover_text, voice_style, music_cue, sfx_cue}, video_request {motion_prompt, duration_seconds, camera}, provider_todos.`,
    },
  ];
}
