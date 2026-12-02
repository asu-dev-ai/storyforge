# 01 — Benchmark Results (Local, Model-Free)

## Methodology
- Engine: `skia-python` + `ffmpeg` (local, installed). No generative models.
- Resolution: 1280x720, 30fps, 90 frames per benchmark (3s).
- Metrics: render wall time, peak Python memory (tracemalloc), ffprobe stream/format metadata.
- Script: `benchmarks/run_benchmarks.py`. Outputs: `benchmarks/outputs/*.png`, `*.mp4`, `report.json`.

## Benchmarks (required by Part 2)
1. **B1 Character** — one detailed procedural character, facial blink/mouth movement, body motion.
2. **B2 Multi-character** — three independently animated characters in one environment.
3. **B3 Environment** — layered sky/buildings/ground/foreground with parallax camera motion.
4. **B4 Infographic** — animated bars, labels, percentages, particles.
5. **B5 Documentary sequence** — simulated footage-like backdrop + character + motion graphics overlay + transition bar.

## Actual results (2026-12-02, local run)
Source: `benchmarks/report.json`

| Benchmark | Frames | FPS | Res | Render s | Peak Py MB | MP4 bytes | PNG | Description |
|---|---:|---:|---:|---:|---:|---:|---|---|
| b1_character | 90 | 30 | 1280x720 | 34.561 | 0.30 | 81,817 | `outputs/b1_character.png` | One detailed character with facial expressions, head/body movement |
| b2_multi_character | 90 | 30 | 1280x720 | 37.099 | 0.30 | 176,584 | `outputs/b2_multi_character.png` | Three independently animated characters in one environment |
| b3_environment | 90 | 30 | 1280x720 | 43.365 | 0.27 | 38,035 | `outputs/b3_environment.png` | Layered environment with parallax and camera movement |
| b4_infographic | 90 | 30 | 1280x720 | 39.649 | 0.28 | 71,356 | `outputs/b4_infographic.png` | Animated chart, numbers, text, particles, transitions |
| b5_documentary_sequence | 90 | 30 | 1280x720 | 46.978 | 0.29 | 58,678 | `outputs/b5_documentary_sequence.png` | 2D illustration + character + simulated footage + motion graphics + transitions |
| b6_opencv_qa | 90 | 30 | 1280x720 | n/a | n/a | see outputs | `outputs/b6_opencv_qa.png` | OpenCV 5.1.0 edge/contrast/black-ratio QA overlay; metrics in `benchmarks/opencv_qa_report.json` |

All outputs verified by ffprobe: 1280x720, 30/1, 3.000s, 90 frames.

## Known limitations
- Procedural Skia prototypes, not final production-quality documentary visuals.
- No Blender/Manim/Motion Canvas/HyperFrames runtime benchmarks executed in this environment (not installed / not run).
- Character is simple articulated puppet, not full skeletal mesh deformation or production rig.
- "Simulated footage" in B5 is procedural backdrop, not licensed real-world footage.