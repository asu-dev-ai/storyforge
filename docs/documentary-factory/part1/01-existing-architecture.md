# 01 — Existing Architecture Diagram

```mermaid
flowchart LR
  U[User / Operator] -->|edit files / dispatch workflow| REPO[Git Repo]
  REPO --> SF[Storyforge Project\n.opencode/skills/storyforge]
  REPO --> RM[Remotion Scaffold\nremotion/]
  REPO --> GHA[GitHub Actions]

  SF --> SCRIPT[script.json/script.txt]
  SF --> SHOTS[shots.json]
  SF --> CUES[cues.json]
  SF --> STYLE[style_profile.json]
  SF --> CFG[pipeline.config.json]

  GHA --> W1[storyforge-render.yml]
  GHA --> W2[remotion-render.yml]
  GHA --> W3[workflow-status.yml]

  W1 --> SG[setup_gate.sh]
  W1 --> TTS[Fish Audio TTS\noptional, FISH_API_KEY]
  W1 --> RP[render_pipeline.py]
  RP --> TF[time_fit.py]
  RP --> AL[align_shots_to_timeline.py]
  RP --> LN[lint_shots.py]
  RP --> AS[audio_score.py]
  RP --> VT[voice track build]
  RP --> DR[driver.py]
  DR --> PE[puppet_engine.py]
  DR --> SL[scene_lib.py]
  RP --> MX[mix_master.sh / ffmpeg]
  RP --> QC[qc_video.py]
  W1 --> ART[Artifacts\nstoryforge-final, storyforge-qc]

  W2 --> RSYNC[remotion/src/data.json]
  W2 --> RRENDER[@remotion/renderer]
  RRENDER --> RART[remotion-video artifact]
```

## Architecture style
- **Monorepo, file-driven batch pipeline.** No service layer, no DB, no frontend app.
- **Two render paths:** Skia/FFmpeg procedural (primary) and Remotion template (secondary).
- **CI-first execution:** GitHub Actions can produce artifacts; local scripts possible.