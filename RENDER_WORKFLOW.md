# Storyforge GitHub Actions Render Workflow

This repo includes `.github/workflows/storyforge-render.yml` for rendering the next video on GitHub Actions.

## What it does
- Installs ffmpeg + Python deps on `ubuntu-latest`
- Runs `scripts/setup_gate.sh`
- Optionally generates voice lines via Fish Audio (`FISH_API_KEY` secret)
- Runs `scripts/render_pipeline.py --parallel 2` (timeline, lint, bed, voice track, parallel shot render, mix/master, QC)
- Uploads `out/final.mp4` and `out/qc.json` artifacts

## Optional future provider secrets (not required)
- `SEEDANCE_API_KEY`, `GOOGLE_API_KEY`, `KLING_API_KEY`, `RUNWAY_API_KEY`
- `pipeline.config.json` keeps external providers disabled by default; local `storyforge` renderer is used.

## Required repo contents (project dir)
Default project dir: `.opencode/skills/storyforge`

Expected files:
- `script.json` and `script.txt`
- `shots.json`
- `cues.json`
- `style_profile.json`
- `driver.py`
- `scripts/` and `profiles/` from storyforge skill

## Secrets
Add GitHub Actions secret:
- `FISH_API_KEY` = your Fish Audio API key (do **not** commit it)

## Run
1. Push repo to GitHub.
2. Go to **Actions > Storyforge Render > Run workflow**.
3. Download `storyforge-final` artifact.

## Notes
- This workflow renders; creative steps (idea/script/shot planning) can still be done in chat, then commit the generated project files.
- Do not commit `fish api.txt`, `voices/`, or `out/`.
- For better map visuals, place a map image at `.opencode/skills/storyforge/assets/map.png` (the driver will overlay/animate route on it when present).
- Phase 1 quality updates: camera-aware zoom, richer procedural map, varied scene assignment. Continue iterating by pushing driver/scene_lib/shots changes.

## Option 2: Remotion workflow (motion graphics / template renders)
- Workflow: `.github/workflows/remotion-render.yml`
- Scaffold: `remotion/`
- Data: `remotion/src/data.json` (generated from storyforge `shots.json` + `timeline.json`)
- Sync: `python remotion/sync_data.py`
- Run: **Actions > Remotion Render > Run workflow** to render the current data-driven composition.

