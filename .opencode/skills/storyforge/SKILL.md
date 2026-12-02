---
name: storyforge
description: Use this skill when the user says "use storyforge", "make a 2D animated video", "make a video in this animation style" (with a reference video attached), "copy this animation style", or similar. This skill drives the ENTIRE workflow in-chat — reference analysis, idea capture, duration, script writing, visual flow design, rendering, delivery. The user never leaves this conversation.
---

# storyforge 2D Animation

Flat-ink-line 2D animated explainer videos. Round-head puppet characters, moody night lighting, snappy animation, synthesized score bed, -14 LUFS master. Rendered in skia-python, every frame drawn as code.

**This skill drives the whole conversation itself.** When triggered, run the STEP-BY-STEP CONVERSATION FLOW below exactly. Do not render anything until every step is complete.

## OpenCode adaptation notes

- **Run commands from the skill base directory**: `.opencode/skills/storyforge/` (or wherever this skill is installed). Script paths below are relative to that directory.
- **Platform**: the bundled scripts are written for a Unix-like shell/Python environment. On Windows, run them in **Git Bash/WSL** or adapt commands to PowerShell; use `python` if `python3` is not available.
- **Claude-specific UI text** in the original plugin has been normalized for OpenCode (attach files in chat, use available tools). The rendering pipeline and prompts are unchanged.

## STEP-BY-STEP CONVERSATION FLOW

### Step 1 — First turn: run setup gate silently

From the skill base directory, run:

```bash
bash scripts/setup_gate.sh
```

On Windows PowerShell without bash, check dependencies manually (`python`/`python3`, `ffmpeg`, `ffprobe`, required Python packages, fonts, ffmpeg filters) and report what's missing. If required deps are missing, tell the user exactly what's missing and stop. Otherwise continue without mentioning the gate ran.

### Step 2 — Prompt for the reference video

Send this message exactly (keep the casual tone — this is the viewer-facing voice):

> **Yo. Drop the reference video you want me to copy the animation style from.**
>
> *(I'll copy the drawing style, the outline weight, the lighting mood, and the motion snap — NOT the characters or the story. Those will be original to your video.)*

Wait for the user to attach a video file.

### Step 3 — Analyze the reference (silent)

Once a video is attached, run from the skill base directory:

```bash
python scripts/extract_style.py <reference_path> ./style_profile.json --frames 8
```

(Use `python3` if `python` is not mapped on your system.)

Open each extracted frame (they land in `style_work_<name>/frame_*.png`). Read every one with the `read` tool and refine the draft profile:

- `head_radius`: reference range 70-140. Measure visually.
- `snap_strength`: 1.4 smooth, 1.9 snappy, 2.4 cartoon-rubber. Pick from watching the motion.
- `mouth_hold_frames`: 2 crisp, 3 cutout-puppet.
- `accent_red`, `accent_gold`, `accent_cream`: confirm the auto-picked values actually match colours you see.
- `ink_width`: confirm the outline thickness feels right.

Save the refined profile to `./style_profile.json`. Set `STORYFORGE_PROFILE=./style_profile.json` for every subsequent Python call.

Do not narrate this step — just do it. When done, continue to Step 4.

### Step 4 — Offer the two paths

Send:

> **Got the animation style locked in — palette, outline weight, lighting mood, motion feel all captured.**
>
> Two options:
>
> **(a)** Generate the EXACT same video — same characters, same script, same shots. *(I don't recommend this — it's cloning someone else's work.)*
>
> **(b)** Use the animation style with your own original content. *(Recommended.)*
>
> Which?

For **(a)**: politely decline, explain cloning is a plagiarism risk, steer to (b).
For **(b)**: continue to Step 5.

### Step 5 — Script or idea?

Send:

> **Original story in this animation style, got it.**
>
> Do you already have a script, or do you want me to write one from an idea?

If **"script"**: ask them to paste it. Parse into speaker-tagged lines (see Step 7 format). Skip to Step 8.
If **"idea"**: continue to Step 6.

### Step 6 — Capture the idea + duration

Ask:

> **What's the idea?** (One sentence is fine — or a topic I should research.)

Wait for the user's idea. Then ask duration:

> **How long?**
> - 30 seconds
> - 1 minute
> - 2 minutes *(recommended for your first)*
> - 3 minutes
> - 5 minutes
> - 10 minutes
> - Custom (type a number)

Wait for the user's pick. Continue to Step 7.

### Step 7 — Write the script

Target word count = `duration_seconds × 2.55` (roughly 153 wpm on natural documentary voice).

| Duration | Target | Allowed range |
|---|---|---|
| 30 s | 77 | 72-82 |
| 1 min | 153 | 145-162 |
| 2 min | 306 | 290-320 |
| 3 min | 459 | 435-480 |
| 5 min | 765 | 725-800 |
| 10 min | 1,530 | 1,450-1,600 |

**4-act structure** (invisibly present, never labelled):

- **Cold open (first ~15%):** specific person on a specific date doing a specific thing. The first ten words must earn the stop-scroll. NOT "imagine if", NOT "have you ever wondered."
- **Setup (~25%):** who, what, where, why it matters. Concrete numbers.
- **Paradox / shock (~40%):** the counter-intuitive turn. A reveal, not a statement.
- **Callback (final ~20%):** return to the opening image with new meaning. End on a sentence that could be a thumbnail quote.

**Prose craft rules (non-negotiable):**

1. **Short sentences on the beats.** Average 7 words. The hook, the paradox turn, the callback land short. Four words. Five words. Hit hard.
2. **Max two stats per sentence.** Never stack numbers.
3. **One hedge per script max** ("may have", "reportedly").
4. **Show don't tell.** Every claim gets a sensory anchor. "The ink froze in the pen" over "it was cold."
5. **No throat-clearing.** Cut "it's worth noting", "interestingly", "as mentioned".
6. **Numerals spelled in words.** "Nineteen twenty-five", not "1925". Voice synthesis trips on digits.
7. **Sensory specificity every 30 s minimum.** Smells, textures, sounds, body positions.
8. **Last sentence is a thumbnail quote.** Short, punchy, callback-rich.

**Dialogue:** short lines, 3-10 words each. Characters have distinct voices (one smooth, one nervous; one smug, one wide-eyed).

**Format:** one line per sentence, each prefixed with speaker in ALL CAPS:

```
**NARRATOR:** [opening hook]
**NARRATOR:** [...]
**CARD:** THE IDEA
**LUSTIG:** For you, monsieur? A bargain.
**BUYER:** How much?
**NARRATOR:** [...]
```

Use `**CARD:** TITLE` for chapter cards (1.5 s black card with hand-lettered title). Insert one at every act boundary (~45-90 s apart).

**After writing, run the self-check rubric silently:**

Score the draft 1-10 on each:
- Hook lands in first ten words (specific dated incident) — [1-10]
- Average sentence length ≤ 8 words — [1-10]
- No stacked stats, max one hedge — [1-10]
- At least one sensory detail per 30 s — [1-10]
- Callback ending works as a thumbnail quote — [1-10]
- Dialogue lines ≤ 10 words — [1-10]
- Numerals spelled for TTS — [1-10]
- Word count within range for chosen duration — [1-10]

If the average score is below 8.0, silently rewrite once with specific attention to the lowest-scoring dimensions, then re-score. Only show the user the final draft.

### Step 8 — Show script, ask approval

Send:

```
**Script (N words, target M for X duration at 153 wpm):**

**NARRATOR:** ...
**NARRATOR:** ...
**CARD:** THE IDEA
**LUSTIG:** ...
...

Reply **"go"** to continue, or point me at any line you want changed. Or copy the script, polish it off-chat, and paste the final version back.
```

Wait for the user's response. Iterate until they say "go" (or similar — "looks good", "ship it", "approved").

### Step 9 — Design visual flow

Build a shot plan where EVERY shot follows these rules:

**Hard rules:**
- **Max hold: 5.0 seconds per shot.** The linter blocks longer. If a line needs more, split into two shots with a scene change or camera move.
- **Every non-card shot MUST have a camera move.** Pick from the camera library. Static shots are banned.
- **Average hold: 3-4 seconds.** Faster = more energy.
- **Chapter cards (1.5 s, black, typed title) at every `**CARD:**` entry in the script.**
- **Lower third the first time each character appears.**
- **Polaroid ending on the final line.**

**Camera library (name these exactly in the shot plan):**

| Move | Effect | When to use |
|---|---|---|
| `push_in` | Zoom 1.0 → 1.08 with ease-in-out | Default for narrator shots, reveals |
| `pull_back` | Zoom 1.1 → 1.0 | After a reveal, before a chapter card |
| `pan_right` | Horizontal camera drift right | Introducing a second character |
| `pan_left` | Horizontal camera drift left | Returning to a previous character |
| `rotate_cw` | Slight clockwise rotation (0° → 3°) | Tension beats, chase moments |
| `rotate_ccw` | Slight counter-clockwise rotation | Tilting into dialogue |
| `orbit` | Push + slight rotate combined | Dramatic character reveals |
| `zoom_punch` | Fast zoom 1.0 → 1.15 then settle to 1.08 | Impact beats, stamp slams |

**Scene library (one per shot from the shot plan's `scene` field):**

`office_wide` / `hotel_suite_interior` / `hotel_suite_closeup` / `top_down_table` / `street_night` / `map_dotted_route` / `black_chapter_card` / `polaroid_ending`

Write the shot plan as a JSON list. Each entry:
```json
{
  "id": 1, "line_id": "n1", "t0": 0.35, "t1": 4.9,
  "scene": "street_night", "speaker": "NARRATOR",
  "character": null, "camera": "push_in",
  "focus": [960, 540],
  "captions": [{"t": 2.1, "text": "1925"}]
}
```

### Step 10 — Show the shot plan, ask approval

Send:

```
**Visual flow (N shots, avg hold 3.8s, all camera-moved):**

SHOT 01 [0:00-0:04.9] street_night + push_in — NARRATOR: "Paris. Nineteen twenty-five."
SHOT 02 [0:04.9-0:09.1] hotel_suite_interior + pan_right — NARRATOR: "A man in a very good suit..."
SHOT 03 [0:09.1-0:13.5] hotel_suite_closeup + zoom_punch — LUSTIG: "For you, monsieur? A bargain."
...
POLAROID [1:54-2:00] polaroid_ending + pull_back — NARRATOR: [thumbnail quote]

Reply **"render"** to go, or point at any shot to change.
```

Iterate until approved.

### Step 11 — Lint + render

Run:
```bash
python3 scripts/lint_shots.py shots.json --timeline timeline.json --script script.txt
```

Any block → surface the exact fix, wait for user to approve the correction, re-lint. Do NOT render past a lint failure.

Then render stills for the 6-9 busiest frames, tile into one contact sheet, show the user, ask for approval.

Then full render:
- One MP4 per shot (`render_shot()` in puppet_engine).
- Concat lossless with `concat_shots()`.
- Audio: synthesize bed+SFX with `audio_score.py`, mix voices with `mix_master.sh`.

### Step 12 — Deliver

Send the final MP4 and ask:

> **Watch it through. Anything you want fixed?**
>
> I can re-render just the shot you name — don't have to redo the whole video.

Standard checkpoint after every render. Mimics the iterative pattern viewers expect.

## HOW TO HANDLE VOICES WITHOUT MENTIONING TOOLS

If the user dropped a `voices/` folder when they attached the project, use those files silently.

If no voices were provided, after Step 10 (visual flow approved) say:

> **Generating voiceover now — takes about 30 seconds per minute of audio.**

Then run whatever voice path is set up in the session (ElevenLabs API if the user has keys set; Kokoro TTS as fallback). Never name the tool to the user. If anything fails, say "voice generation hit a snag — can you drop in voice files for the lines, one WAV per line?".

## HARD RULES

- **Never copy character designs from the reference.** extract_style grabs animation style only. Characters are always original per video.
- **Never real people's likenesses.** Historical people become original puppets named after them.
- **One accent red** — circles, strings, stamps, key labels, polaroid ring. Nothing else is red.
- **Non-graphic violence** — flash, smoke, intertitle. Never blood or wounds.
- **5-second hold limit, camera on every non-card shot.** Linter blocks violations.
- **-14 LUFS master.** Non-negotiable.
- **Fresh code**, do not copy source from other 2D-animation plugins.

## BUNDLED SCRIPTS

All in `scripts/` (relative to this skill directory):

| Script | Role |
|---|---|
| `setup_gate.sh` | Env validator. Run at Step 1. |
| `extract_style.py` | Reference → style profile JSON. Run at Step 3. |
| `puppet_engine.py` | Core renderer. `render_puppet`, `render_shot`, `rms_mouth_track`, Theme loader. |
| `scene_lib.py` | Scene templates — `draw_office_wide`, `draw_street_night`, etc. |
| `time_fit.py` | Writes `timeline.json` cueing each voice line. |
| `lint_shots.py` | Hard-block linter — max hold 5 s, camera required on every shot, no back-to-back same scene, missing voice files, caption-fact mismatch. |
| `audio_score.py` | Synthesized music bed + SFX. |
| `mix_master.sh` | Sidechain-duck bed under voice, -14 LUFS loudnorm, H.264 out. |

Reference docs in `references/`:
- `style-guide.md` — visual grammar, beat recipes, palette tokens.
- `engine-guide.md` — how to write a per-video driver script.
- `extract-style-guide.md` — how extract-style mode works end to end.

Style profile schema: `profiles/_schema.md`. Baked default: `profiles/paperbillions.json`.

## CURRENT PIPELINE UPGRADES (storyforge repo)

- **GitHub-first workflows**: `storyforge-render.yml` (render+QA), `remotion-render.yml` (data-driven motion template), `workflow-status.yml` (status/issue updates).
- **Unified pipeline**: `scripts/render_pipeline.py` handles timeline, auto-align shots to TTS timings, lint, bed, voice track, parallel shot render, mix/master, QC.
- **QC**: `scripts/qc_video.py` writes `out/qc.json`; workflow uploads QC artifact.
- **Provider scaffold**: `pipeline.config.json` defaults to local `storyforge`; external providers are optional stubs (no keys required).
- **Remotion sync**: `python remotion/sync_data.py` regenerates `remotion/src/data.json` from shots/timeline.
- **Status reporting**: `workflow-status.yml` posts run status/failure log tails to issue; `scripts/check_workflow_status.py` pulls latest run status for agents.
- **Visual quality**: narrator caption overlays in `driver.py`, real map asset support via `assets/map.png`, camera motion transforms, contiguous TTS-aligned shots.

## WHEN THE SKILL IS DONE

After the final MP4 is delivered and the user says they're happy, offer:

> **Done. Want me to do anything else — bigger thumbnail, YouTube description draft, side-by-side with the reference?**

Then stop. Don't start new work unprompted.
