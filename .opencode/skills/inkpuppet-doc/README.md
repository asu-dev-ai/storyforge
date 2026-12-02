# inkpuppet

Long-form 2D animated explainer videos rendered from a reference video and an idea. Flat cel-shaded round-head puppet characters with one thick ink outline on everything, moody night-lit sets with glowing lamps and windows, snappy animation that overshoots and settles, synthesized score bed and SFX, final master at -14 LUFS.

**One chat. One tool. The skill drives everything.** Attach a reference video from any animation channel, answer four short questions, get a finished MP4 back. Script, cast, scene choices, camera moves, voice, music — all handled inside the chat.

> **OpenCode adaptation:** this copy was adapted for OpenCode workspace skill use. The original package was a Claude plugin; the rendering scripts and workflow are preserved.

## To use it (OpenCode)

1. Ensure this folder is available as an OpenCode skill at `.opencode/skills/inkpuppet-doc/` (this workspace copy already is). Load/use the `inkpuppet-doc` skill.
2. Attach a reference video (30-90 s screen-recorded from the YouTube channel whose style you want to copy).
3. Say *"use the inkpuppet-doc skill"*.
4. The skill runs the whole flow — analyses the reference style, asks whether to clone or use-style-only (always pick use-style-only), asks for your idea, asks for duration, writes the script, shows you the shot plan, renders, delivers.

You never leave the chat.

## What inkpuppet copies from the reference

- Drawing style (outline weight, line uniformity)
- Lighting mood (palette, darkness level, bloom)
- Motion feel (snap vs smooth)

## What it does NOT copy (always original per video)

- Character designs
- Background sets
- Story
- Script
- Shot plan

## What it makes

- 1080p MP4 (16:9 or vertical on request), 30 fps.
- Narrator + character voices, synthesized music bed, SFX, -14 LUFS master.
- Chapter cards at every act boundary, polaroid ending on the closer.

## Requirements

- Python 3.9+ with `skia-python`, `numpy`, `scipy`, `pillow`, `soundfile`.
- `ffmpeg` with `libx264`, `loudnorm`, `sidechaincompress`.
- Three Google Fonts (CaveatBrush / Kalam / PermanentMarker) — auto-downloaded or Liberation fallback.

Run `scripts/setup_gate.sh` once to confirm everything.

## Honest limits

- **Not a 1:1 style clone.** inkpuppet copies the animation grammar of any reference — palette, outline weight, lighting, motion. It doesn't copy character designs (and shouldn't — that's plagiarism). For a reference in a totally different style family (watercolour, 3D Pixar, pixel art), the output is "inkpuppet, tuned to your reference's palette and mood" rather than a true style match.
- **Renders take time.** About 10-15 minutes of compute per minute of video at 1080p. The skill handles this in the background while you do other things.
