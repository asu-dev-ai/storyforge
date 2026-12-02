# 05 — Performance Bottleneck Report

## Observed/current likely bottlenecks
1. **Shot rendering CPU cost** — Skia/Python per-frame draw, per-shot ffmpeg encode. Parallelism limited (`parallel_shots` default 2).
2. **TTS latency/rate limits** — external Fish Audio calls; network-dependent; no local fallback.
3. **Concat/copy assumptions** — concat demuxer requires compatible streams; failures appear late.
4. **No frame/asset cache** — unchanged shots/assets rerendered.
5. **Single-machine CI limits** — GitHub Actions runner time/storage/RAM constraints; no chunk resume.
6. **Font/dep variability** — setup gate handles some deps; rendering quality varies by fonts/assets.

## Risks for long-form documentary
- 8-20 min video = many shots; linear render time and artifact size grow quickly.
- Memory spikes from large images/audio buffers.
- No scene-level retry/recovery; one failure can waste run.

## Recommended mitigations
- Scene-level chunk rendering + manifest.
- Hash-based asset/frame cache.
- Shot-level rerender only for failed/dirty shots.
- Low-memory mode (lower res/fps, sequential render).
- Optional GPU path only for optional engines; CPU fallback mandatory.
- Persist job state/checkpoints in SQLite/JSONL (no external DB required initially).