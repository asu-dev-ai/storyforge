# 02 — Selection and Integration (Part 2)

## Selected immediate path
- **Primary model-free render core:** existing Storyforge Skia+FFmpeg pipeline.
- **Prototype/QA tooling:** Pillow/numpy/ffmpeg now; add OpenCV later for CV-based QA (edge/contrast/overlap/text readability checks).
- **Optional adapters (future, evidence-gated):** Manim for math/infographic scenes; Motion Canvas/Remotion/HTML engines for motion graphics; Blender for isolated high-end 3D (respect GPL boundary).

## Integration architecture
```text
SceneSpec (JSON) -> RendererAdapter
  - skia_storyforge (default, model-free)
  - remotion_motion (optional)
  - manim_explainer (optional)
  - blender_3d (optional, isolated)
 -> Frames/MP4 -> Mix/QA -> Final
```

## Implemented now (minimal, no breakage)
- Part 2 benchmark harness and generated outputs (local).
- Docs/reports for audit, selection, and limitations.

## Not claimed
- No full character skeletal animation engine integrated.
- No Blender/HyperFrames/Manim production benchmarks run here.
- No end-to-end documentary factory complete (Part 3 scope).