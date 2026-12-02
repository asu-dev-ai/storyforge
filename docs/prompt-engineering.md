# Prompt Engineering — Storyforge Director (Cloudflare Worker)

## Kya hai ye

`cf-worker/src/director.ts` — storyforge skill ke proven rules ko Cloudflare Worker ke
prompt engine me port karta hai. Ye module **sirf prompts build karta hai**; model ko
khud call nahi karta, kuch fabricate nahi karta.

## Duration tiers (kis video me kya hoga)

| Tier | Duration | Strategy | LLM calls (est.) | Kya banega |
|------|----------|----------|------------------|------------|
| **short** | 30s–2min | single-pass full plan + self-check | 2 | hook, 3-7 titles, full script (word budget ±5%), 4-10 scenes har scene me camera move + visual prompt, SEO, voiceover, thumbnail prompt |
| **medium** | 2–10min | beat sheet → per-chapter scenes → assembly → self-check | 2 + chapters (4-6) | 4-act chapter plan (0..duration contiguous), har chapter ke scenes alag call me (token limit safe), phir merge + SEO chapters aligned |
| **long** | 10–20min | same as medium, chapters ≤180s split | 2 + chapters (6-12) | wahi — single-pass yahan truncate hota, isliye hierarchical |

## Hard rules jo prompt enforce karta hai (storyforge skill se ported)

1. **Word budget** = `duration_seconds × 2.55` (153 wpm), ±5% allowed.
2. **4-act structure**: cold open 15% (specific person/date/event, first 10 words earn
   the stop-scroll, no "imagine if"), setup 25%, paradox 40%, callback 20%.
3. **Prose craft**: short beats (≤12 words avg), max 2 stats/sentence, one hedge max,
   sensory anchor per claim, no throat-clearing, **numerals spelled for TTS**
   (Fish Audio Ethan digits pe trip karta hai), last line = thumbnail quote.
4. **Shot rules**: max 5.0s hold per shot, camera move on EVERY non-card shot
   (`push_in, pull_back, pan_left, pan_right, rotate_cw, rotate_ccw, orbit, zoom_punch`),
   avg hold 3-4s, chapter cards 1.5s, lower third on first appearance, polaroid ending.
5. **Aspect ratio**: 16:9 horizontal safe margins; 9:16 subject centered, text in
   middle 80% (captions clip nahi honge).
6. **Self-check rubric**: 8 dimensions scored 1-10; avg < 8.0 → ek rewrite pass with
   concrete fixes.

## Level comparison (honest)

| Capability | Pehle (prompt-engine.ts alone) | Ab (director.ts + wiring) |
|---|---|---|
| Duration math | sirf "sum ≈ duration" | word budget + scene budget + chapter plan |
| 15-20 min video | single JSON call → truncate/fail risk | hierarchical chapters, har call chhota |
| Story structure | koi rule nahi | 4-act enforced |
| TTS safety | nahi | numerals spelled, pacing notes |
| Shot discipline | free text | camera enum + 5s max hold + rubric |
| Verification | nahi | 8-dim self-check, rewrite if <8.0 |

## References (kya adopt kiya, kahan se)

- **storyforge skill** (`.opencode/skills/storyforge/`) — primary source: word table,
  4-act, prose rules, camera library, lint rules, rubric.
- **f/prompts.chat** (143k★, CC0 prompt content) — staged prompt decomposition pattern.
- **GitHub research** (`faceless-youtube-factory`, `ai-video-script-generator`,
  `llm-prompt-engineering-framework`) — stage separation + structured output schema
  patterns. Sirf patterns adopt kiye; koi code copy nahi, koi integration claim nahi.

## Honest limits

- Worker heavy render nahi kar sakta (FFmpeg/Skia/Manim) — render GitHub Actions me hai
  (`render-content-plan.yml`).
- Self-check ek aur LLM call hai; agar provider JSON degrade kare to plan fir bhi
  save hota hai with `generation_meta.self_check = "unavailable"`.
- Hindi voiceover abhi `coming_soon`; English = Fish Audio Ethan
  (`reference_id 536d3a5e...`, `s2.1-pro-free`).
