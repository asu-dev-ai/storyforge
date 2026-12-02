# 14 — Implementation Plan, Dependencies, and Risks

## Implementation plan
1. **Preserve baseline** — keep Storyforge/Remotion workflows green.
2. **Schema foundation** — Pydantic/dataclass models for Project/SceneSpec/Asset/Job/QA.
3. **Legacy adapter** — import/export existing Storyforge files.
4. **Provider abstraction** — mock + config; Iceman adapter only after verified docs/test.
5. **Prompt registry** — versioned prompts, manual approval, rollback.
6. **Template registry** — category/template manifests and validation.
7. **Scene compiler** — script/beat -> SceneSpec JSON.
8. **Renderer adapters** — Storyforge first, then Remotion/Blender/OpenCV as evaluated.
9. **Job/QA system** — scene-level cache/retry, QA report.
10. **Frontend** — simple controls + dashboard over job API.

## Dependencies
- Python 3.11+, ffmpeg, skia-python, pillow, numpy, scipy, soundfile, pydantic (proposed).
- Optional: Node/Remotion, Blender, OpenCV, Promptfoo.
- External: verified AI text provider docs/keys; optional Fish TTS.

## Risks
| Risk | Impact | Mitigation |
|---|---|---|
| Iceman API unknown | Cannot integrate claimed provider | Keep mock/abstract; require real docs+test before claim |
| Scope too large | Partial/insecure system | Phase gates, no fake completion, benchmark evidence |
| Long-form render cost | CI timeouts/memory | Chunking, scene cache, low-memory mode, local runner option |
| License incompatibility | Legal/compliance risk | Full dependency/license audit before adoption |
| Visual quality gap | "Not documentary-grade" | Evidence-based benchmarks in Part 2; no static-zoom-only substitution |
| Breaking existing app | Regression | Adapter layer, compatibility tests, side-by-side workflows |

## Part 1 completion gate
- [x] Audit completed
- [x] Architecture documented
- [x] AI framework candidates evaluated (doc-level)
- [x] Iceman verification attempted; missing info documented
- [x] Provider abstraction designed
- [x] Specialist agent pipeline designed
- [x] Research/factual verification designed
- [x] Category/template architecture designed
- [x] Implementation plan with dependencies/risks presented
- [ ] Working Iceman integration demo — **blocked by missing verified API docs**