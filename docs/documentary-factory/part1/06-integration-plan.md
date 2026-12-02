# 06 — Integration Plan

## Principle
Upgrade by **adding modular subsystems and adapters** around existing Storyforge/Remotion pipelines. No big-bang rewrite.

## Integration layers
1. **Core domain schema** — DocumentaryProject, Chapter, Beat, SceneSpec, AssetRef, RenderJob, QAReport.
2. **Adapters**
   - `VisualRendererAdapter`: storyforge-skia (existing), remotion, future blender/opencv engines.
   - `VoiceAdapter`: fish-tts (existing), local/offline placeholder, future providers.
   - `AITextProviderAdapter`: iceman (when verified), openai-compatible, local/mock.
   - `ResearchAdapter`: manual sources, web search provider, local corpus.
3. **Orchestrator** — stage-based pipeline with checkpoints and scene-level retries.
4. **Compatibility** — `legacy/storyforge` importer/exporter mapping old script/shots/cues to new SceneSpec.

## No-break rules
- Keep `scripts/render_pipeline.py`, `driver.py`, existing workflow inputs/outputs working.
- New workflows added side-by-side; old ones retained.
- Any schema change versioned (`schema_version`) with migration script.