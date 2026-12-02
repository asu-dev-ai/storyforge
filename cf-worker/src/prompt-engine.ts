export interface PromptMessage {
  role: "system" | "user";
  content: string;
}

export interface PlanInput {
  idea: string;
  audience?: string;
  duration?: string;
  platform?: string;
  tone?: string;
  language?: string;
  goal?: string;
  brand?: string;
  callToAction?: string;
  extraInstructions?: string;
}

function clean(value: unknown): string {
  return typeof value === "string" ? value.trim() : "";
}

function inputBlock(input: PlanInput): string {
  return JSON.stringify(
    {
      idea: clean(input.idea),
      audience: clean(input.audience) || "general audience",
      duration: clean(input.duration) || "60 seconds",
      platform: clean(input.platform) || "YouTube",
      tone: clean(input.tone) || "clear, engaging, credible",
      language: clean(input.language) || "English",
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
Input JSON:
${inputBlock(input)}

Return JSON with keys: script, pacing_notes, estimated_word_count, cta.`,
    },
  ];
}

export function buildSceneBreakdownPrompt(input: PlanInput): PromptMessage[] {
  return [
    { role: "system", content: SYSTEM_JSON },
    {
      role: "user",
      content: `Stage: Scene-by-scene breakdown.
Break the script into production-ready scenes. Each scene must be concrete enough for image generation and editing.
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
Input JSON:
${inputBlock(input)}

Return JSON with keys: voiceover_script, pronunciation_notes, pacing_markers.`,
    },
  ];
}

export function buildFullPlanPrompt(input: PlanInput): PromptMessage[] {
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
- scene.id should be stable like "scene_01".
- scene.index starts at 1.
- durations should approximately sum to requested duration.
- seo.chapters should align with scenes.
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
Plan input:
${inputBlock(input)}

Scene JSON:
${JSON.stringify(scene, null, 2)}

Return JSON with keys: scene_id, image_request {prompt, negative_prompt, aspect_ratio, style_notes}, audio_request {voiceover_text, voice_style, music_cue, sfx_cue}, video_request {motion_prompt, duration_seconds, camera}, provider_todos.`,
    },
  ];
}
