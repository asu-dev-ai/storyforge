# 07 — Incremental Implementation Roadmap

## Phase 1 (Part 1, current)
- Audit, architecture, evaluations, designs, plans. **No production claims.**

## Phase 2 — Foundation schemas/adapters
- Add `documentary_factory/` package with Pydantic/dataclass schemas: Project, Script, SceneSpec, Asset, Job, QA.
- Implement legacy importer/exporter for Storyforge files.
- Add CLI: `factory init`, `factory validate`, `factory render --adapter storyforge`.

## Phase 3 — Model-free visual/template base
- Procedural asset library (SVG/vector/raster) and style presets.
- SceneSpec -> Storyforge/Remotion adapter.
- Benchmark harness (PNG/MP4 + metrics JSON).

## Phase 4 — AI intelligence (text-only)
- Provider abstraction + mock provider + verified provider adapters.
- Specialist agent stages with structured outputs and validation.
- Prompt registry/versioning/eval hooks.

## Phase 5 — Documentary frontend/job system
- Simple web UI or local app UI; job queue; progress; retry/cancel.
- Project persistence (SQLite/JSON files).

## Phase 6 — End-to-end validation
- Complete short documentary from idea -> final MP4 with QA report.
- Performance and limitation reports. No completion claims without artifacts.