# Part 3 — Factory Backend Integration (Model-Free)

Status: **Implemented (backend/demo scope)**. This pass adds a usable file-based job system, richer semantic rendering, procedural assets, and an end-to-end demo producing MP4+SRT+QA report. No generative AI models are used.

## What is implemented

### 1) File-based job queue (`documentary_factory/jobs/queue.py`)
- Create/list/get/update jobs persisted as JSON manifests under `.factory/jobs/` by default.
- Scene-level statuses: `pending`, `running`, `completed`, `failed`, `skipped`.
- Scene retry metadata: `attempts`, `max_retries`, `last_error`, timestamps, `metadata`.
- Job retry: `retry_scene`, `retry_job`, `can_retry_scene`.
- Crash recovery: `recover_stale_jobs(stale_after_seconds=...)` marks stale `running` scenes/jobs as failed with `stale_running` error; retryable scenes can be retried.
- Atomic JSON writes (`.tmp` then replace).

### 2) CLI job commands (`documentary_factory/cli.py`)
- `job-submit <project_json> [--jobs-root .factory/jobs]`
- `job-status <job_id> [--jobs-root ...] [--recover-stale] [--stale-seconds N]`
- `job-list [--status ...] [--jobs-root ...] [--recover-stale]`
- `job-retry <job_id> [--scene-id ...] [--jobs-root ...]`

Existing commands preserved: `validate-scene`, `to-storyforge`.

### 3) Richer semantic render (`documentary_factory/integration/render_project.py`)
- Scene transitions: `transitions.to_next` supports `fade` (ffmpeg xfade/acrossfade) and `cut` (concat). Transition duration via `transitions.duration_s`.
- SFX cues: deterministic procedural SFX generated via numpy/wave (beep/tone/pop/whoosh). Scene `sfx_cues` support `t/time/at`, `type`, `duration_s`, `freq`, `volume`.
- Narration audio input: if scene has existing narration audio file (`narration_audio`/`audio`/`voiceover` or `asset_refs.narration_audio`), it is used; otherwise silent placeholder audio is generated.
- Audio mix: narration + SFX + optional bed audio (`asset_refs.bed_audio` or project `metadata.bed_audio/music/background_music`) mixed into per-scene WAV, muxed with ffmpeg.
- Subtitles/SRT: generated from narration text, chunked and distributed over scene duration; written as `.srt`.
- QA gates: ffprobe duration/resolution checks, black-frame ratio and low-contrast ratio checks via OpenCV sampling, first-frame decode check via OpenCV/PIL. QA report JSON embedded in render report and marked `passed/failed`.
- Output: MP4 + SRT + QA/report JSON. `render_project(..., output_basename=...)` supported.

### 4) Procedural asset pack (`documentary_factory/assets/`)
Generated deterministically by `generate_assets.py` (Pillow + simple SVG). No copyrighted downloads.
- `textures/`: `paper_texture.png`, `blueprint_grid.png`, `film_grain.png`, `diagonal_stripes.svg`
- `icons/`: `camera.png`, `microphone.png`, `document.png`, `laptop.png`, `chart.png`, `gear.svg`
- `markers/`: `map_pin_red.png`, `arrow_up_blue.png`, `circle_green.png`, `map_pin_amber.svg`
- `manifest.json`, `README.md`, `generate_assets.py`

### 5) End-to-end demo (`documentary_factory/integration/demo_part3.py`)
Runs a small 2-scene project through job queue + render pipeline and writes:
- `documentary_factory/examples/output/part3_demo.mp4`
- `documentary_factory/examples/output/part3_demo.srt`
- `documentary_factory/examples/output/part3_demo_report.json`

## Commands

```bash
# Regenerate procedural assets
python documentary_factory/assets/generate_assets.py

# Job CLI
python -m documentary_factory.cli job-submit documentary_factory/examples/sample_project.json --jobs-root .factory/jobs
python -m documentary_factory.cli job-list --jobs-root .factory/jobs
python -m documentary_factory.cli job-status <job_id> --jobs-root .factory/jobs
python -m documentary_factory.cli job-retry <job_id> --jobs-root .factory/jobs

# Part 3 end-to-end demo
python documentary_factory/integration/demo_part3.py

# Render any project with SRT+QA report
python -m documentary_factory.integration.render_project --project documentary_factory/examples/sample_project.json --output-dir documentary_factory/examples/output --report documentary_factory/examples/output/sample_report.json
```

## Outputs (Part 3 demo)

Generated in `documentary_factory/examples/output/`:
- `part3_demo.mp4` - final muxed video with audio and transitions
- `part3_demo.srt` - generated subtitles from narration
- `part3_demo_report.json` - render + QA report (includes QA gates)
- `part3_demo_project.json` - demo project input
- intermediate segment/audio files (`_segment_*`)

Verified run (2026-12-02, local):
- `scene_count`: 2
- `total_duration_s`: 8.0 (scene sum); final video duration 7.5s due to 0.5s fade xfade overlap
- `qa_passed`: true
- QA gates: duration/resolution/black_frames/contrast/first_frame_decode all OK
- SRT entries: 4
- Video probe: h264, 1280x720, 30fps, 225 frames, ~363 KB
- Job demo status: `completed`

## QA gates

The QA report checks:
- **Duration**: ffprobe duration within tolerance of expected total.
- **Resolution**: matches requested render width/height.
- **Black frames**: sampled frames checked for near-black mean/std; fails if ratio too high.
- **Contrast**: sampled frames checked for low stddev; fails if ratio too high.
- **Decode sanity**: first frame decodable via OpenCV/PIL.

## Limitations / honest gaps

- **No generative AI**: narration is subtitle/text only unless an external narration audio file is provided. SFX are simple procedural tones/noises.
- **Audio mixing is basic**: waveform mixing via numpy/wave + ffmpeg mux; no loudness normalization, ducking, or advanced DSP.
- **Transitions are basic**: fade/cut only; xfade fallback may use simple concat on filter failure.
- **QA is heuristic**: black/contrast thresholds are simple; not a perceptual quality model. No OCR/subtitle readability checks.
- **Asset pack is procedural placeholders**: useful for pipeline wiring and deterministic demos, not production art.
- **Job system is file-based/in-process**: no daemon, no locking beyond atomic rename, no distributed workers. Crash recovery is timestamp/staleness based.
- **Storyforge compatibility**: existing adapter/CLI paths retained; full Storyforge render pipeline integration not revalidated in this pass beyond existing files untouched.
- **SRT timing is approximate**: narration split by character chunks distributed evenly across scene duration, not aligned to real speech. SRT is generated from pre-transition scene durations; when xfade transitions overlap scenes, subtitle timestamps can run slightly past final video duration.

## Files changed/added (Part 3)

- `documentary_factory/jobs/queue.py` - enhanced queue + crash recovery
- `documentary_factory/jobs/README.md` - updated docs
- `documentary_factory/cli.py` - job-submit/status/list/retry commands
- `documentary_factory/integration/render_project.py` - transitions, SFX, audio mix, SRT, QA gates
- `documentary_factory/integration/render_factory.py` - compatibility wrapper
- `documentary_factory/integration/demo_part3.py` - end-to-end demo
- `documentary_factory/assets/*` - procedural asset pack + generator
- `docs/documentary-factory/part3/README.md` - this document
