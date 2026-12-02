# Part 2/3 Bridge — Minimal End-to-End Model-Free Factory Integration Demo

## What was built

A minimal integration bridge that turns a validated `documentary_factory` project JSON into a rendered MP4 and a QA report, using only deterministic/model-free components:

- **Sample project**: `documentary_factory/examples/sample_project.json`
  - 2 scenes, 17.0s total (`scene_01_office` 9.0s, `scene_02_metrics` 8.0s).
  - Valid against `documentary_factory.core` Project/SceneSpec validation.
  - Uses project-level `visual_style`/`render_settings` and scene fields: `background`, `characters`, `camera`, `objects` (label, bar_chart), `motion_effects`, `narration`.

- **Renderer**: `documentary_factory/integration/render_project.py`
  - Loads and validates project JSON via `documentary_factory.core.validate` / `Project.from_dict`.
  - Renders each scene frame-by-frame with `documentary_factory.visual` (Skia Canvas, backgrounds, Character rig, BarChart/LabelBox, camera/motion, fade).
  - Pipes raw RGBA frames to `ffmpeg` to encode per-scene MP4 segments (`libx264`, `yuv420p`).
  - Concatenates segments with `ffmpeg` concat demuxer (`-c copy`) into final MP4.
  - Samples frames during render and runs `analyze_frame` QA checks (Pillow/numpy heuristics).
  - Writes QA/report JSON with per-scene metrics, warnings, ffprobe metadata, and artifact paths.
  - No generative image/video/diffusion/neural visual pipeline; no paid API.

- **GitHub Actions workflow**: `.github/workflows/documentary-factory-demo.yml`
  - Installs Python deps: `skia-python pillow numpy soundfile opencv-python-headless`.
  - Installs ffmpeg.
  - Runs the demo and uploads `documentary_factory/examples/output/` as artifact.

## Command

From repository root:

```bash
python -m documentary_factory.integration.render_project \
  --project documentary_factory/examples/sample_project.json \
  --output-dir documentary_factory/examples/output \
  --report documentary_factory/examples/output/factory_demo_report.json
```

## Outputs

Produced by the actual run:

- `documentary_factory/examples/output/factory_demo.mp4`
- `documentary_factory/examples/output/factory_demo_report.json`
- Intermediate segments: `_segment_00_scene_01_office.mp4`, `_segment_01_scene_02_metrics.mp4`
- Concat list: `_concat_list.txt`

## Measured metrics (actual local run)

Environment observed during run:
- Windows, Python 3.14
- `ffmpeg 9.1-full_build-www.gyan.dev`
- `skia-python`/Pillow/numpy available in workspace

Final video (ffprobe):
- Duration: **17.0s**
- Resolution: **1280x720**
- FPS: **30/1** (510 frames)
- Codec: **H.264 (libx264), yuv420p, High profile**
- File size: **467,345 bytes** (~456.4 KiB)
- Bit rate: **219,927 bps** (format)

Render/report metrics:
- Scene count: **2**
- Total frames: **510**
- Total render seconds: **100.16s**
- Overall throughput: **5.092 frames/s**
- Report JSON size: **48,687 bytes**

Per-scene:

| Scene | Duration | Frames | Render s | Segment bytes | QA warning union |
|---|---:|---:|---:|---:|---|
| `scene_01_office` | 9.0s | 270 | 53.538 | 304,928 | `large_empty_space` |
| `scene_02_metrics` | 8.0s | 240 | 46.325 | 163,165 | `large_empty_space`, `low_detail`, `too_bright` |

QA notes: warnings come from simple model-free heuristics in `documentary_factory.visual.quality.analyze_frame`; they are signals, not semantic ground truth. Flat infographic/background regions can trigger empty-space/low-detail/brightness warnings even when intentionally clean.

## Gaps remaining for full Part 3

- **Audio/narration/TTS/music/SFX mixing**: renderer is video-only; `sfx_cues` and `narration` are not synthesized/mixed.
- **Richer scene semantics**: current mapping supports simple background selection, character pose/expression placement, labels, and bar charts. It does not yet cover full SceneSpec semantics (complex actions, transitions, asset refs, lighting simulation, advanced motion effects).
- **Transitions/composition**: segments are hard-concatenated; no crossfades, wipes, or beat/chapter-aware timeline composition.
- **Template-driven generation**: sample is hand-authored; Part 3 should connect template registry/AI planning outputs to validated project JSON.
- **Performance**: ~5 fps throughput on this machine for 1280x720 Skia frames is acceptable for a demo but slow for long-form production; needs profiling/caching/parallelism.
- **QA coverage**: current QA is frame-statistics heuristics only; no subtitle legibility checks, no temporal flicker detection, no audio-loudness/AV sync checks.
- **Storyforge integration path**: adapter exists (`documentary_factory/adapters/storyforge_adapter.py`) but this demo does not execute Storyforge rendering; Part 3 should define explicit handoff/interop contracts and tests.
- **Robustness/packaging**: CLI ergonomics, dependency checks, deterministic seeds/config, CI fixtures, and cleanup policy for intermediate artifacts need hardening.
- **Artifact policy**: demo output was generated locally for evidence; CI workflow uploads artifacts rather than committing generated binaries. Consider `.gitignore`/LFS policy for large generated media.
