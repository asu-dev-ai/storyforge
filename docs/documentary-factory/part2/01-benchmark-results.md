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

## Status
Benchmark run was launched in background. Check `benchmarks/outputs/report.json` and MP4/PNG files for actual measured results. Do not treat this doc as evidence until outputs exist.

## Known limitations
- These are procedural Skia prototypes, not final production-quality documentary visuals.
- No Blender/Manim/Motion Canvas/HyperFrames runtime benchmarks executed in this environment.
- Character rig is simple articulated puppet, not full skeletal mesh deformation.