# 00 — Repository Audit and Selection (Part 2)

> Documentation-level audit from public repo pages/docs on 2026-12-02. No installs/benchmarks performed for external repos unless noted. Licenses/capabilities must be re-verified before adoption.

## Image/visual production candidates

| Repo | License (observed) | What it actually is | Fit for model-free documentary | Risks | Verdict |
|---|---|---|---|---|---|
| Graphite (`GraphiteEditor/Graphite`) | Apache-2.0 + MIT | Node-based 2D vector/raster/procedural editor/app | Strong design inspiration; possible future asset tooling, not a drop-in render backend | Large app, Rust/WASM stack, integration complexity | **Inspiration / future tooling**, not immediate engine |
| Blender (`blender/blender`) | GPL (Blender) | Full 3D DCC suite; Python API, headless rendering | Powerful for 3D/cinematic scenes and character rigs | GPL implications, heavy deps, not installed, high RAM/CPU | **Optional adapter** for high-end 3D, CPU-fallback risky |
| SceneC (`guilhermebkel/scenec`) | MIT | YAML scene -> SVG compiler with text critiques; agent-oriented | Good for procedural SVG scene generation/validation | Small/young project, SVG-focused, not full video engine | **Candidate** for SVG/scene prototyping |
| OpenCV (`opencv/opencv`) | Apache-2.0 | Computer vision/image processing library | Useful for traditional CV (edge/palette/composition checks) | cv2 not installed locally; some features limited without ML | **Candidate** for QA/image analysis modules |

## Animation candidates

| Repo | License (observed) | What it actually is | Fit | Risks | Verdict |
|---|---|---|---|---|---|
| Givemotion (`givemotion/givemotion`) | MIT | HTML/CSS/JS code-to-video engine for agents; headless Chrome+ffmpeg | Strong for motion-graphics/captions/UI demos; deterministic-ish workflow | Different paradigm from Skia; browser dependency; not same as character rig engine | **Candidate adapter** for motion-graphics scenes |
| Opus Motion Library (`GovinduSasanka/opus-motion-library`) | MIT | Large Remotion/React motion library (templates/blocks) | Useful as reference/template library; Remotion-compatible | Remotion/React dependency; template reuse needs license/attribution checks per asset | **Reference/template source**, selective reuse |
| Motion Canvas (`motion-canvas/motion-canvas`) | MIT | TS generator-based animation/editor | Good for programmatic explainer animations | Different runtime/toolchain; editor-oriented | **Candidate** for explainer/infographic adapter |
| Blender | GPL | 3D animation/render | Best for advanced 3D/rigs if adopted | GPL + heavy | **Optional** |
| HyperFrames (`heygen-com/hyperframes`) | Apache-2.0 | HTML-to-video/AI video editor framework, headless Chrome+ffmpeg | Strong motion graphics/captions/remake workflows | Product surface large; browser render costs; verify license of bundled assets | **Candidate adapter** for HTML/overlay scenes |
| Manim (`ManimCommunity/manim`) | MIT | Python math/explainer animation engine | Good for educational/infographic scenes | Python+ffmpeg+latex deps; style specific | **Candidate** for explainer adapter |

## Selection (evidence-based, current environment)
- **Immediate (available now):** Skia + Pillow + ffmpeg (already installed) — use for procedural 2D image/animation prototypes and benchmarks. No generative models.
- **Next adapters to prototype:** OpenCV (install when approved) for QA/CV checks; Manim/Motion Canvas/Remotion-based tools for explainer scenes; Blender only as optional isolated adapter with explicit GPL boundary.
- **Do not integrate blindly:** Graphite (too large), HyperFrames/Givemotion/Opus (evaluate runtime/cost/license of assets before bundling).

## Required honesty
- No external repo was installed/benchmarked in this pass except local Skia/PIL/ffmpeg.
- No claims of production readiness for unbenchmarked engines.