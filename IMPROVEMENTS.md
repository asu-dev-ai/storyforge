# Storyforge Improvements (GitHub Actions / Pipeline)

This repo includes a local-first Storyforge pipeline plus scaffolding for higher-end production workflows.

## Implemented now (no external AI keys required)
- **Unified pipeline**: `scripts/render_pipeline.py` (timeline -> lint -> bed -> voice track -> parallel shot render -> mix -> QC)
- **QC report**: `scripts/qc_video.py` produces `out/qc.json` (streams/duration/loudnorm check)
- **Parallel shot rendering**: `--parallel N` (workflow uses 2)
- **Provider config scaffold**: `pipeline.config.json` with optional providers (seedance/veo/kling/runway) disabled by default
- **External provider adapter stub**: `scripts/provider_render.py`
- **GitHub Actions secrets placeholders**: `SEEDANCE_API_KEY`, `GOOGLE_API_KEY`, `KLING_API_KEY`, `RUNWAY_API_KEY` (optional, not required)
- **Remotion data-driven template**: same shots/timeline synced to `remotion/src/data.json`
- **Local quality pass**: camera-aware motion in driver (pan/rotate/orbit/punch + subtle drift), richer procedural map route rendering, varied scene assignments

## Next high-impact upgrades (when you want them)
1. **Keyframe-first I2V**: generate keyframe image per shot, then animate via provider adapter.
2. **Audio-first beat sync**: lock scene durations to measured TTS + beat markers.
3. **Real map/B-roll compositor**: map tiles/satellite overlays + stock footage retrieval/caching.
4. **Character/style consistency**: reference images/style locks per character/scene.
5. **Shot-level rerender in CI**: matrix jobs for failed shots only; cache intermediates.
6. **Quality post-pass**: deflicker, upscale, interpolation, color grade presets.

## Notes
- No Seedance/Google/Veo API keys are required for the current pipeline.
- External premium providers can be added later by implementing `scripts/provider_render.py` adapters and setting repo secrets.
