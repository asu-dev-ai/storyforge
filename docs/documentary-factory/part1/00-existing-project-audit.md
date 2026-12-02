# 00 — Existing Project Audit (Phase Zero)

## Repository inspected
- Root: `D:\New folder (2)` (git repo, `master`, recent commits through `aca5507`).
- Main app: `.opencode/skills/storyforge/` (Skia/FFmpeg procedural short-video pipeline).
- Secondary: `remotion/` (data-driven Remotion scaffold).
- CI: `.github/workflows/storyforge-render.yml`, `remotion-render.yml`, `workflow-status.yml`.
- Docs: `RENDER_WORKFLOW.md`, `IMPROVEMENTS.md`, skill docs.

## Frontend/backend/database/APIs
- **Frontend:** None. No web UI/app frontend in repo. Interaction is through files, CLI scripts, and GitHub Actions dispatch.
- **Backend:** No persistent backend service. Scripts run as CLI/batch jobs.
- **Database:** None. State is file-based (`script.json`, `shots.json`, `timeline.json`, `cues.json`, `style_profile.json`, `pipeline.config.json`, artifacts).
- **APIs/contracts:** No public HTTP API. Internal script contracts are file schemas and CLI args. External API use: Fish Audio TTS (`https://api.fish.audio/v1/tts`) when generating voices; GitHub Actions/artifacts/secrets.

## Current image generation backend
- **Model-free/procedural:** `driver.py` + `scripts/puppet_engine.py` + `scripts/scene_lib.py` draw frames with Skia; FFmpeg encodes shot MP4s.
- **No generative image/video/diffusion model in rendering path.** `pipeline.config.json` contains disabled external provider stubs (seedance/veo/kling/runway) marked as external API adapters; not implemented/used by default.

## Animation/rendering pipeline
- Shot rendering: `driver.py` per-shot draw function, camera motion, captions, scene primitives.
- Audio: Fish TTS voice lines, `time_fit.py` timeline, `align_shots_to_timeline.py`, `audio_score.py` bed, `mix_master.sh` loudness/master.
- Video assembly: per-shot MP4s + `concat_shots` (ffmpeg concat demuxer, stream copy).
- Remotion: separate template renders from `remotion/src/data.json`.

## Voiceover/music/SFX
- Voiceover: Fish Audio TTS (`_gen_fish.py` existed locally; workflow has generation step; secret `FISH_API_KEY`).
- Music/SFX: `scripts/audio_score.py` generates bed/SFX from `cues.json`.
- Mix: `scripts/mix_master.sh` to `-14 LUFS`.

## Video assembly/output formats
- Outputs: per-shot MP4, `out/video.mp4`, `out/voice.wav`, `out/bed.wav`, `out/final.mp4`, `out/qc.json`, contact sheets/stills (older flow).
- Resolution/FPS: configured (default 1920x1080/30).

## Reusable components
- `render_pipeline.py` orchestration, `time_fit.py`, `align_shots_to_timeline.py`, `lint_shots.py`, `qc_video.py`, `check_workflow_status.py`.
- `pipeline.config.json` provider/config scaffold.
- GitHub Actions workflow patterns, artifact upload, status reporter.
- Skia scene primitives and shot schema concepts.

## Technical limitations
- No long-form documentary structure, chapters, research/evidence, or scene graph beyond short shots.
- No persistent project DB, job queue, resume/cancel UI, or multi-user frontend.
- Character animation is basic puppet/overlay; not skeletal rig/multi-character interaction.
- Asset library/templates are minimal.
- External "premium" provider adapters are stubs only.
- TTS depends on Fish API; no local/offline model-free TTS integrated.

## Deployment/GitHub Actions
- `storyforge-render.yml`: ubuntu-latest, installs ffmpeg/python deps, setup gate, optional Fish voice generation, runs `render_pipeline.py --parallel 2`, uploads `storyforge-final` and `storyforge-qc`.
- `remotion-render.yml`: renders Remotion template.
- `workflow-status.yml`: reports requested/in_progress/completed to issue/summary.

## Dependencies/licenses (observed)
- Python: `numpy`, `scipy`, `pillow`, `soundfile`, `requests`, `skia-python` (installed in CI; verify licenses before production bundling).
- System: ffmpeg, fonts.
- Node: `fish-audio` in root package.json; Remotion deps in `remotion/package.json`.
- License audit is incomplete: requires per-dependency SPDX/license review and transitive dependency check (Part 2/11 item).
