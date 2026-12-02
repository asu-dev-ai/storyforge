# 04 — Reuse vs Replacement Report

## Reuse (keep, extend via adapters)
| Area | Current | Action | Rationale |
|---|---|---|---|
| FFmpeg/Skia rendering | `driver.py`, `puppet_engine.py`, `scene_lib.py` | **Reuse** | Model-free procedural rendering already works; fits constraint. |
| Timeline/audio fit | `time_fit.py`, `align_shots_to_timeline.py`, `audio_score.py`, `mix_master.sh` | **Reuse/extend** | Useful for narration sync; extend for chapter/scene-level long-form. |
| Lint/QC | `lint_shots.py`, `qc_video.py` | **Reuse/extend** | Add black frame, missing assets, subtitle/audio checks. |
| CI workflows | storyforge/remotion/status workflows | **Reuse** | GitHub-first execution and artifact reporting exist. |
| Provider config shape | `pipeline.config.json` | **Extend** | Add AI text providers, TTS, research, asset adapters; keep visual providers model-free. |
| Remotion | scaffold | **Reuse as optional motion-graphics renderer** | Good for infographics/titles; not a replacement for procedural engine. |

## Replace/major refactor (with compatibility plan)
| Area | Current | Action | Compatibility plan |
|---|---|---|---|
| Project model | ad-hoc files in skill dir | **New project/workspace schema** | Keep old `script/shots/cues/timeline` import path; add converter. |
| Content generation | manual script/shots | **New documentary planning system** | Add optional AI-assisted pipeline producing same shot schema. |
| Asset management | scattered local files | **New asset library** | Keep direct file refs; add asset IDs and resolver. |
| Job execution | single workflow/script run | **New job queue/recovery** | Keep CLI entrypoints; wrap with job state/chunk retries. |
| Frontend | none | **New UI** | No existing UI to break; expose APIs/adapters. |

## Do not replace
- Existing working Storyforge CLI/workflow behavior.
- Existing output artifact names/formats unless versioned and documented.