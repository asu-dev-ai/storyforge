# 03 — Module Dependency Map

| Module | Depends on | Used by | Notes |
|---|---|---|---|
| `driver.py` | `puppet_engine.py`, `scene_lib.py`, `shots.json`, `timeline.json`, style profile | `render_pipeline.py`, manual CLI | Shot rendering entry |
| `scripts/render_pipeline.py` | time_fit, align, lint, audio_score, driver, mix, qc, ffmpeg | GitHub workflow | Main orchestrator |
| `scripts/time_fit.py` | script.json, voices, soundfile | pipeline | Builds timeline |
| `scripts/align_shots_to_timeline.py` | shots.json, timeline.json | pipeline | TTS drift fix |
| `scripts/lint_shots.py` | shots/timeline/voices/script | pipeline | Pre-render validation |
| `scripts/audio_score.py` | cues.json, numpy/soundfile | pipeline | Bed/SFX generation |
| `scripts/mix_master.sh` | ffmpeg | pipeline | Loudness/master |
| `scripts/qc_video.py` | ffprobe/ffmpeg | pipeline | Post-render QC |
| `scripts/provider_render.py` | pipeline.config | future adapters | External stubs only |
| `remotion/*` | Node, Remotion, data.json | remotion workflow | Independent path |
| `.github/workflows/*` | repo scripts, secrets | GitHub Actions | CI orchestration |

## External dependencies
- Fish Audio API (optional voices). GitHub API (status/artifacts). ffmpeg/libx264. Python packages. Node/Remotion packages.