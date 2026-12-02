# 02 — Current Pipeline Diagram

```mermaid
flowchart TD
  A[Idea / script edit] --> B[script.json + script.txt]
  B --> C[shots.json + cues.json + style_profile.json]
  C --> D{Voices available?}
  D -- no + FISH_API_KEY --> E[Fish Audio TTS generation]
  D -- yes --> F[timeline.json via time_fit.py]
  E --> F
  F --> G[align_shots_to_timeline.py]
  G --> H[lint_shots.py]
  H --> I[audio_score.py -> bed.wav]
  H --> J[build voice.wav]
  H --> K[driver.py parallel shot render]
  K --> L[out/shot_XX.mp4]
  L --> M[concat -> out/video.mp4]
  J --> N[mix_master.sh]
  I --> N
  M --> N
  N --> O[out/final.mp4]
  O --> P[qc_video.py -> out/qc.json]
  P --> Q[GitHub artifacts / local output]
```

## Contract boundaries
- Input contracts: `script.json`, `shots.json`, `cues.json`, `style_profile.json`, `pipeline.config.json`.
- Generated: `timeline.json`, `voices/*`, `out/*`.
- Quality gate: lint before render; QC after mix.