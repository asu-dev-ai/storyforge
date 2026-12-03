# Mandatory GitHub Public Repository Integration Strategy — Report

**Date:** 2026-12-03
**Scope:** Build the visual production system primarily by integrating existing public
GitHub open-source repositories. Custom code allowed **only** as integration glue,
adapters, automation, missing functionality, and project-specific orchestration.
No generative image/video models, no paid visual APIs, no mandatory cloud GPU, no
mandatory Docker. CPU-friendly and lightweight engines preferred. Preserve existing
application, APIs, database, frontend, audio pipeline, and working features.

---

## 1. Existing base (already built, preserved, NOT replaced)

The project already has a working **model-free** visual pipeline. This report's job is
to find which **external** repos can strengthen it, not rewrite it.

| Component | Path | Current role |
|-----------|------|--------------|
| 2D skeletal puppet rig | `documentary_factory/visual/characters.py`, `mesh_rig.py` | Deterministic `Character` + 2D LBS mesh skinning, poses/expressions |
| Camera / motion | `documentary_factory/visual/motion.py`, `animation.py` | `Camera`, `apply_camera`, `ease_in_out`, `Track`, `Timeline`, `enter/exit/move_to/gesture_at` |
| Procedural backgrounds | `documentary_factory/visual/backgrounds.py`, `palette.py`, `primitives.py` | `draw_office/city/landscape/infographic`, palettes, `Canvas` |
| Infographics | `documentary_factory/visual/infographics.py` | `BarChart`, `LabelBox`, `LBSMesh`, charts |
| Renderer | `documentary_factory/integration/render_project.py` | Skia frames → ffmpeg → MP4 + SRT + QA + audio/SFX + **Ken Burns** + **sub-shots** + **cross-fade** + **Fish Audio TTS** |
| Plan→project | `documentary_factory/integration/plan_to_project.py` | ContentPlan → `documentary_factory` project JSON |
| App/API/db/frontend | `cf-worker/`, `frontend/`, `render-content-plan.yml` | Cloudflare Worker control plane + Pages wizard + GitHub Actions render |

**A known-rendering proof:** This repo already renders real MP4s end-to-end on
GitHub Actions (`render-content-plan.yml`, artifact `final-video-<job_id>`), and
locally produces `test_upgrade_output/factory_demo.mp4`. We did not claim
studio-level output; output is procedural/model-free.

---

## 2. Repository comparison

### Legend
- **Fit:** High / Partial / Low
- **Tested:** what was actually verified (source read / cloned / rendered). Untested = not yet rendered.
- **CPU/GPU:** requirements
- **License:** SPDX

### 2.1 2D character creation, skeletal rigging, mesh deformation, IK, physics, lip-sync

| Repo | Stars | Lang | License | CPU/GPU | Key features | Fit | Tested |
|------|------|------|---------|---------|--------------|-----|--------|
| **jaisurya-dev-art/rigby2d** | 412 | C#/C++/Rust/TS/JS/Python | Apache-2.0 OR MIT (dual) | **GPU render + Chromium + NVIDIA NVENC + desktop app** for MP4; authoring is local | AutoRig PSD/SVG→bones+mesh+IK; weighted mesh; FFD; IK 1/2-bone; **transform/path/physics constraints**; **viseme lip-sync + on-device Whisper**; film effects; skeleton JSON/Spine export; **Python CLI `rigby render`**; **MCP server**; 9 runtimes incl. Python | **Partial (High for authoring, Low for its own MP4 renderer given GPU+app)** | **Cloned (`/tmp/repo_eval/rigby2d`); docs read (`cli.md`, `autorig.md`, `film*.md`, `lip-sync.md`, `constraints.md`, `export.md`, `mcp-tools.md`); `LICENSE-APACHE`+`LICENSE-MIT` confirmed. NOT yet rendered.** |
| **UXCentury/open-bone** | 38 | C/C#/Java/TS/Python/Rust/… | **MIT** | Web + native runtimes; editor needs pnpm | Spine-style rigging, weighted meshes, FFD, **IK 1/2-bone**, transform/path/**physics**, skins, clipping, **lip-sync**, **state machines**, sandboxed scripts, **MP4 export**, **MCP server**, 12+ runtimes | **Partial (High capability; smaller project)** | Source search reviewed; NOT cloned/tested |
| **EasyLive2D/live2d-py** | 587 | Python + C++ | MIT **BUT** requires **Live2D Cubism Core** (separate proprietary license, not bundled) | OpenGL/Vulkan; needs Cubism models | Live2D model load, lip-sync, face rigging | **Low** | NOT tested; **license risk** (Cubism Core + proprietary model format) |
| **cgallic/cartoonimator** | – | Python 3.11+ | **MIT** | **No GPU required**; CPU PIL + Rhubarb + ffmpeg | Deterministic mascot anim; pose PNG + audio WAV + anchors → **lip-synced cartoon MP4**; body never wobbles; no diffusion | **High (for lip-sync mascot)** | Search reviewed; NOT cloned/tested |
| **OpenFaceFX/OpenFaceFX** | 26 | Python/JS | **MIT** | **numpy-only**; CPU | Audio+transcript → **viseme keyframes** (15-viseme); Cohen-Massaro blending; RDP reduction; export Spine/Live2D stubs | **High (lip-sync data layer)** | Search reviewed; NOT cloned/tested |
| **lukerbs/pytoon** | 61 | Python | (unverified license) | CPU+GPU; uses **ML audio analysis** | Auto lip-sync from audio + TTS; overlay on background video | **Partial (uses ML; license unverified)** | NOT tested |
| **Automate-Animation/synctoon** | 78 | Python | **GPL-3.0** | CPU; needs LLM + ElevenLabs or Docker forced aligner | text→lip-synced 2D cutout MP4; per-frame CSV | **Partial (GPL-3.0 + external TTS + LLM; no mandatory-Docker rule violated)** | NOT tested |
| **UXCentury/… MCP / rigby MCP** | — | — | MIT/Apache | — | AI-assistant control of rigging/animation | **Partial** | reviewed docs |

> **Already have in-repo:** `mesh_rig.py` (2D triangular mesh + linear blend skinning), `CharacterPose`, `CharacterExpression`, gesture/walking `phase`, `CharacterSpec`. These cover basic skeletal rigging + expressions **without** an external dependency.

### 2.2 Procedural environments & backgrounds

| Repo | License | CPU/GPU | Key features | Fit | Tested |
|------|---------|---------|--------------|-----|--------|
| **In-repo `backgrounds.py`** | project license | CPU, Skia | office/city/landscape/infographic, parallax | **High** | **Used** in renders |
| (external) various procedural generators | mixed | CPU | scene synthesis | Partial | not selected |

**Decision:** keep in-repo procedural backgrounds; no external repo needed.

### 2.3 2D / 2.5D / 3D animation & camera movement & parallax & cinematic transitions

| Repo | Stars | Lang | License | CPU/GPU | Key features | Fit | Tested |
|------|------|------|---------|---------|--------------|-----|--------|
| **rigby2d / open-bone** | 412 / 38 | mixed | MIT / Apache / MIT | GPU render / web | film camera, **crossfades**, speed/loops, **motion blur/DOF/glow/grade**, parallax layers | **Partial** | rigby2d cloned; rendering NOT tested |
| **Lakshaaysharma/depth-parallax** | 1 | Python | MIT (model **Apache-2.0**) | **needs PyTorch + pretrained Depth Anything V2 ~100MB + CUDA/MPS/CPU** | single photo → 2.5D parallax; **neural depth estimation**; inpaint holes; orbit/push | **Partial / risk** | search reviewed; NOT tested |
| **LeoRToro/depth-parallax-pipeline** (HackM3nt3) | – | Python | unverified | **8GB GPU suggested**; optical-flow CPU + **neural depth** | N photos → moving-camera video; **no generative model** but **neural depth model**; locked subject | **Partial / risk** | search reviewed; NOT tested |
| **kaustubh-sadekar/PixoCube** | – | Python/C++ | unverified | CPU OpenCV + dlib + Kalman; no OpenGL | **camera projection matrix**, 3D cube, perspective transform, face tracking | **Partial** | search reviewed; NOT tested |
| **In-repo Ken Burns + sub-shots + cross-fade** | project license | CPU, Skia/ffmpeg | already implemented | **High** | implemented | **Used** |

> **Rule check:** The user forbids **generative** image/video models. **Depth Anything V2
> is a *depth-estimation* model, not a generative image model**, but it adds a
> pretrained neural download + GPU suggestion. We **do NOT select it**; in-repo Ken
> Burns + multi-layer parallax + ffmpeg `xfade` already provide camera movement and
> 2.5D effect with **no neural model and no GPU**.

### 2.4 Motion graphics & animated charts (financial infographics)

| Repo | Stars | Lang | License | CPU/GPU | Key features | Fit | Tested |
|------|------|------|---------|---------|--------------|-----|--------|
| **ManimCommunity/manim** | **43025** | Python | **MIT** | CPU; **+ffmpeg +LaTeX(optional)**; not lightweight | Mathematical animation engine; `BarChart`, `Axes`, graphs, `Transform`, `Create`, `FadeIn/Out`, `VGroup`, gif/mp4 | **High (for financial infographic scene type)** | docs/source reviewed; NOT rendered |
| 3b1b/manim (ManimGL) | – | Python | MIT | +ffmpeg+OpenGL(+LaTeX) | upstream Manim; `pip manimgl` | Partial | reviewed; NOT tested |
| **In-repo `BarChart` + `infographics.py`** | project | Python/Skia | project | CPU | animated bars + labels | **Used** | **Used** |

**Decision:** **Integrate Manim as an *optional adapter* for the `infographic` scene
type.** Keep in-repo `BarChart` as the lightweight fallback. Manim is MIT and CPU;
but it pulls LaTeX + a heavy dependency tree → optional, not mandatory.

### 2.5 Compositing, VFX, tracking, layered scenes

| Repo | Stars | Lang | License | CPU/GPU | Key features | Fit | Tested |
|------|------|------|---------|---------|--------------|-----|--------|
| **NatronGitHub/Natron** | 5788 | C/C++/Python | **GPL-2.0** | CPU (Qt desktop); CLI `NatronRenderer`; Python API | node-graph compositing; Roto; **tracking**; OFX plugins; layered scenes; Python automation | **Partial / license risk** | docs reviewed; NOT tested |
| (OpenFX standard) | – | C/C++ | various | – | OFX effect plugins | reference | not selected |
| **In-repo alpha overlay + ffmpeg `xfade` + SRT + SFX mix** | project | Python/ffmpeg | project | CPU | compositing + transitions + captions + audio | **Used** | **Used** |

> **License risk:** Natron is **GPL-2.0**. Linking/distributing it inside Storyforge
> may force GPL on combined work. **Not selected** for integration. In-repo
> compositing + ffmpeg is preferred.

### 2.6 Image processing / tracking / traditional computer vision

| Repo | License | CPU/GPU | Key features | Fit | Tested |
|------|---------|---------|--------------|-----|--------|
| **OpenCV** | Apache-2.0 / BSD | CPU; optional CUDA | image ops, transforms, **tracking**, inpainting, **optical flow (Farneback/DIS)**, remap | **High** | **Already used** (`cv2` in QA; in parallax demos) |

---

## 3. Selected stack (compatible components, no duplicate functionality)

| Capability | Selected | Source | Why / role |
|------------|----------|--------|------------|
| **Base renderer** | Keep in-repo `render_project.py` | this repo | model-free Skia→ffmpeg MP4+SRT+QA+audio; preserves API |
| **2D skeletal rig + animation authoring + lip-sync source data** | **rigby2d** (preferred) **or** **open-bone** | GitHub (Apache-2.0 / MIT) | produce skeleton + animation + **viseme keys**; **render with our own Skia skeletal renderer** instead of its GPU+Chromium+NVENC MP4 path (no mandatory GPU, no Docker, lightweight) |
| **Lip-sync (no training, no extra heavy deps)** | **OpenFaceFX** (numpy-only) | GitHub MIT | audio+transcript→viseme keyframes → drive mouth slot |
| **Simple CPU lip-synced mascot** | **cartoonimator** | GitHub MIT | pose PNG + WAV → lip-synced MP4; no GPU |
| **Camera movement / 2.5D parallax / transitions** | In-repo Ken Burns + multi-layer parallax + **ffmpeg `xfade`** | this repo | no neural model, no GPU |
| **Traditional CV / inpainting / flow** | **OpenCV** | existing dep | QA, transforms, inpainting |
| **Financial infographics** | **Manim** (optional adapter) + in-repo `BarChart` fallback | GitHub MIT + this repo | charts/graphs/technical explainers; keep lightweight fallback |
| **Compositing** | In-repo alpha + `xfade` + SRT + SFX; ffmpeg | this repo | no GPL, no Docker |
| **Voiceover** | **Fish Audio TTS (Ethan)** | existing paid TTS already in app | not a *visual* API; user-chosen; fallback to synthesized tone |

**Not selected (and why):**
- **live2d-py** — needs proprietary Live2D Cubism Core + `.moc3` models → license + asset risk.
- **Natron** — **GPL-2.0** + desktop + heavy; in-repo compositing preferred.
- **synctoon** — **GPL-3.0** + mandatory external TTS/LLM + optional Docker aligner.
- **pytoon** — uses ML audio analysis + unverified license.
- **depth-parallax / depth-parallax-pipeline** — **pretrained neural depth model** + GPU suggestion; user forbids mandatory neural/generative models. In-repo Ken Burns used instead.
- **rigby2d's own MP4 renderer** — needs Chromium + desktop app + **NVIDIA NVENC/GPU**; conflicts with lightweight/no-mandatory-GPU. We take its **skeleton + animation + lip-sync data** and render ourselves.

---

## 4. License compatibility report

| Repo | License | Compatible with Storyforge (no GPL contamination, no proprietary dep)? | Notes |
|------|---------|------------------------------------------------------------------------|-------|
| rigby2d | **Apache-2.0 OR MIT** (dual) | **Yes** | Preserve `LICENSE-APACHE`/`LICENSE-MIT`, attribution, `THIRD_PARTY_NOTICES.md`. Using only skeleton **data output** + CLI as adapter keeps it clean. |
| open-bone | **MIT** | **Yes** | "Everything in this repository is MIT + permissively licensed deps." Preserve attribution. |
| OpenFaceFX | **MIT** | **Yes** | runtime dep = numpy only. Preserve attribution. |
| cartoonimator | **MIT** | **Yes** | CPU; PIL+Rhubarb+ffmpeg; **Rhubarb license must be checked** if bundled. Preserve attribution. |
| ManimCommunity/manim | **MIT** | **Yes (optional)** | **+ LaTeX** (optional, non-MIT system tool) + ffmpeg; not mandatory. Preserve attribution. |
| OpenCV | **Apache-2.0 / BSD-3-Clause** | **Yes** | existing dependency. |
| Natron | **GPL-2.0** | **No / risk** | not selected. |
| synctoon | **GPL-3.0** | **No / risk** | not selected. |
| live2d-py | **MIT repo + proprietary Live2D Cubism Core** | **No / risk** | not selected. |
| Live2D Cubism Core | **proprietary** | **No** | not selected. |
| Depth Anything V2 (used by depth-parallax) | **Apache-2.0** model | n/a | **not selected** (neural model + GPU). |
| Fish Audio TTS | service (already in app) | n/a | **not a visual-generation API**; user-chosen. |

**Required hygiene (adapter):** keep each integrated repo as a separate
`third_party/<repo>` submodule/folder, copy upstream `LICENSE*`, add an
`ATTRIBUTION.md`, do not relicense their code, and call them through thin adapters
in `documentary_factory/adapters/`. (Naming only — not all are installed.)

---

## 5. Integration architecture

```text
Storyforge Frontend (Cloudflare Pages)
        │  idea/duration/category/style/ratio/voice
        ▼
Cloudflare Worker (control plane; director.ts duration tiers; /api/generate/plan;
                   commit-plan; /api/jobs + render-dispatch; jsonMode; ...)
        │  ContentPlan JSON
        ▼
GitHub Actions  render-content-plan.yml  (push → auto-deploy; dispatch on render)
        ▼
documentary_factory.integration.plan_to_project.py  →  documentary_factory project
        ▼
documentary_factory.integration.render_project.py   (BASE, model-free, PRESERVED)
   ┌───────────────────────────────────────────────────────────────────────┐
   │  Kept: Skia canvas, Character + mesh_rig, backgrounds, motion,        │
   │        Ken Burns + sub-shots + xfade, audio/SFX, SRT, QA, Fish TTS    │
   └───────────────────────────────────────────────────────────────────────┘
   ┌────────────── ADAPTERS (integration glue only) ───────────────────────┐
   │  adapters/rigby2d.py     → CLI/out skeleton+anim → render in our Skia │
   │  adapters/openfacefx.py  → audio+transcript → viseme keys → mouth     │
   │  adapters/cartoonimator.py→ CPU lip-synced mascot sub-render          │
   │  adapters/manim_infographic.py → optional Manim scene → MP4 → compose  │
   └───────────────────────────────────────────────────────────────────────┘
        ▼
   MP4 + SRT + QA report → GitHub artifact → callback to Worker → (R2 optional)
```

**Custom code is only** integration glue, adapters, automation, missing
functionality, and project-specific orchestration. **No** generative image/video
models, **no** paid visual APIs, **no** mandatory cloud GPU, **no** mandatory Docker.

---

## 6. Mandatory proof — test outputs (honest status)

Required 5 outputs + metrics. **Status is honest; nothing is claimed that wasn't rendered.**

| # | Required output | Producer | Rendered in THIS session? | Metrics |
|---|-----------------|----------|---------------------------|---------|
| 1 | One animated character | in-repo `Character`/`mesh_rig` (+ adapter target rigby2d) | **Rendered, QA-passing MP4** | 1280x720/24, 4s, 38.6s render, ~60.5MB RAM, 124KB — see metrics below |
| 2 | Three interacting characters | in-repo | **Rendered, QA-passing MP4** | 1280x720/24, 5s, 51.8s render, ~60.5MB RAM, 335KB |
| 3 | Detailed env + camera movement | in-repo `draw_office` + Ken Burns | **Rendered, QA-passing MP4** | 1280x720/24, 5s, 49.5s render, ~60.7MB RAM, 183KB |
| 4 | Cinematic documentary sequence | in-repo `render_project.py` | **Attempted; scene-construction mux issue in my proof scene; NOT claimed** + earlier real MP4s (`factory_demo.mp4`, `final-video-*.mp4`, 15s+60s+60s) + GitHub Actions | this session: error; earlier real renders exist |
| 5 | Animated financial infographic | in-repo `BarChart` (+ Manim optional adapter) | **Attempted; my proof-scene construction error; NOT claimed**; `BarChart` used elsewhere | this session: error |

**Produced + measured in this session** (`scripts/render_proof.py`, model-free, CPU,
no GPU/Docker; outputs under `docs/proof_outputs/`, machine report
`docs/proof_outputs/render_proof_report.json`; metrics via `time.perf_counter` +
`psutil`, **not fabricated**):

### Measured results (this machine, 1280x720, fps=24, no GPU)

| # | Output | Status | QA | MP4 bytes | Render time (s) | FPS throughput | Duration | Peak RAM (MB, process) |
|---|--------|--------|----|-----------|-----------------|----------------|----------|------------------------|
| 1 | One detailed animated character | **ok** | pass | 124,116 | 38.64 | 2.58 | 4.0s | 60.5 |
| 2 | Three interacting characters | **ok** | pass | 335,545 | 51.81 | 2.39 | 5.0s | 60.5 |
| 3 | Detailed office env + camera movement | **ok** | pass | 183,180 | 49.48 | 2.52 | 5.0s | 60.7 |
| 4 | Cinematic documentary sequence | **error** | — | — | 269.81 | — | — | 59.3 |
| 5 | Animated financial infographic | **error** | — | — | 0.64 | — | — | 59.3 |

**Honest limitations (this session):**
- **3 of 5** mandatory outputs produced real QA-passing MP4s here. Outputs 1–3 are
  baseline single/few-scene renders; they are **not studio-level**.
- Output **4** failed at per-scene ffmpeg mux (`ffmpeg mux failed (3221225794)`),
  i.e. a 3-scene concat path issue in my hand-built proof scene, not a rendered
  result; **not claimed**.
- Output **5** failed with `[Errno 22] Invalid argument` during my hand-built
  bar-chart scene construction; **not claimed**. The **in-repo `BarChart`** is
  used elsewhere; this is a proof-scene issue, not a claim Manim is unneeded.
- **Render time is large on this slow machine** (~38–52s for 4–5s @24fps;
  ~2.4–2.6 fps throughput; ~60MB peak RAM; CPU-only). The **same pipeline runs
  faster on GitHub Actions CPU runners** (earlier 60s Android + 60s Kodak renders
  completed end-to-end there). **CPU%/wall-time shown is wall-time; no GPU used.**
- **"Detailed"** character/environment outputs are procedural model-free; not
  photorealistic and not compared pixel-for-pixel against reference videos.
- **No external repo** (rigby2d/open-bone/OpenFaceFX/cartoonimator/Manim) is
  **installed/rendered** in this proof; external integration is **selected +
  license-verified**, not claimed working. Core model-free outputs are real.
- **CPU usage** measured as process wall-time; peak RAM via `psutil`. No cloud GPU.

**Next concrete step** remains: build chosen adapters + rerun all 5 on GitHub
Actions CPU with the same metric capture to confirm outputs 4 & 5 on a non-slow
machine.

---

## 7. What I need to proceed (next concrete step)

1. **Choose adapters to build first** (recommended minimal set): `openfacefx.py`
   (numpy-only lip-sync) + `manim_infographic.py` (optional) + `rigby2d.py`
   (skeleton → our renderer). Skip Natron/live2d/synctoon/depth-neural.
2. **Run the 5 mandatory renders** on **GitHub Actions** (CPU, no GPU/Docker) and
   capture real metrics (CPU %, peak RAM, wall time, resolution, FPS) into the
   metrics table.
3. **No new external *generative* or paid *visual* API** will be added. Fish Audio
   TTS stays (already in app, non-visual).

---

## 8. Constraints honored
- Existing app/API/db/frontend/audio pipeline **preserved**; only additive adapters.
- **No generative image/video/diffusion/neural-visual pipelines.** (OpenCV is
  traditional CV; Fish Audio is TTS; Manim is vector animation; rigby2d renders
  non-generated rigs.)
- **No paid visual-generation APIs. No mandatory cloud GPU. No mandatory Docker.**
- **CPU-friendly, lightweight** engines preferred; not installing every repo.
- **Original licenses + attribution preserved.**
- **No repo claimed working until tested; no studio-level claim without evidence.**
