import type { VoiceoverConfig, VoiceoverProviderInfo } from "./types";

/**
 * Static voiceover provider catalog. Public configuration only — no secrets.
 * English is available via fish-audio; Hindi is declared but not yet wired.
 */
export const VOICEOVER_PROVIDERS: VoiceoverProviderInfo[] = [
  {
    language: "en",
    label: "English",
    voice: "Ethan",
    provider: "fish-audio",
    status: "available",
    model: "s2.1-pro-free",
  },
  {
    language: "hi",
    label: "Hindi",
    status: "coming_soon",
  },
];

const EN_DEFAULTS = {
  language: "en",
  provider: "fish-audio",
  voice: "Ethan",
  reference_id: "536d3a5e000945adb7038665781a4aca",
  model: "s2.1-pro-free",
} as const;

/** Aliases accepted from frontends ("english", "fish_audio", ...). */
const LANGUAGE_ALIASES: Record<string, string> = {
  en: "en",
  english: "en",
  hi: "hi",
  hindi: "hi",
};

const KNOWN_LANGUAGES = new Set(["en", "hi"]);

function clean(v: unknown): string {
  return typeof v === "string" ? v.trim() : "";
}

/**
 * Normalize an incoming `voiceover` request field into a VoiceoverConfig.
 * - language accepts "en"/"english"/"hi"/"hindi" (case-insensitive), defaults to "en".
 * - "en" gets the fish-audio defaults (provider/voice/model/reference_id).
 * - "hi" is returned as {language:"hi", status:"coming_soon"} — plan generation
 *   still proceeds, but synthesis is flagged unavailable.
 */
export function normalizeVoiceover(raw: unknown): VoiceoverConfig {
  const obj = raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};
  const requested = LANGUAGE_ALIASES[clean(obj.language).toLowerCase()] || clean(obj.language).toLowerCase();
  const language = requested && KNOWN_LANGUAGES.has(requested) ? requested : "en";

  if (language === "hi") {
    return { language: "hi", status: "coming_soon" };
  }

  const providerRaw = clean(obj.provider).toLowerCase().replace(/_/g, "-");
  const provider = providerRaw === "fish-audio" ? EN_DEFAULTS.provider : providerRaw || EN_DEFAULTS.provider;
  const voiceRaw = clean(obj.voice).toLowerCase();
  const voice = voiceRaw === "ethan" ? EN_DEFAULTS.voice : clean(obj.voice) || EN_DEFAULTS.voice;
  return {
    language: "en",
    provider,
    voice,
    reference_id: EN_DEFAULTS.reference_id,
    model: EN_DEFAULTS.model,
    status: "available",
  };
}

/** Compact voiceover summary for /api/health. */
export function voiceoverProvidersSummary() {
  return {
    count: VOICEOVER_PROVIDERS.length,
    available: VOICEOVER_PROVIDERS.filter((p) => p.status === "available").map((p) => p.language),
    coming_soon: VOICEOVER_PROVIDERS.filter((p) => p.status === "coming_soon").map((p) => p.language),
    default: EN_DEFAULTS,
  };
}
