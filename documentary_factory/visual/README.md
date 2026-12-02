# documentary_factory.visual

Model-free, deterministic procedural 2D visual module package. It builds simple documentary-style scenes with Skia, renders frames to PNG/MP4 via ffmpeg, and runs basic quality checks with Pillow/numpy. No generative models and no external paid APIs.

## Modules

- `palette.py` - hex color helpers, interpolation, luminance/contrast utilities, named palettes.
- `primitives.py` - `Canvas` wrapper around a Skia raster surface: shapes, text, PNG export, RGBA numpy export.
- `characters.py` - modular 2D character rig with two render modes. Default `puppet` mode: rigid segment drawing. `mesh` mode: 2D LBS mesh deformation, not 3D skeletal mesh/production DCC rig. Explicit joints: `pelvis`, `spine`, `neck`, `shoulder_l/r`, `elbow_l/r`, `wrist_l/r`, `hip_l/r`, `knee_l/r`, `ankle_l/r`. Per-joint rotation, pose presets (`idle`, `walk`/`walking`, `talk`, `point`/`pointing`, `sit`/`sitting`, `celebrate`, `presenting`, `standing`), expression presets (`neutral`, `happy`, `serious`, `surprised`, `sad`, `angry`, `thinking`, `talking`), deterministic walk cycle driven by time/phase, and multiple character appearances via `CharacterSpec`.
- `mesh_rig.py` - deterministic 2D triangular mesh generation, bone hierarchy, LBS weights, bone-transform evaluation, and mesh deformation/rendering for character body parts (head/torso/limbs).
- `backgrounds.py` - procedural backgrounds: office, city, landscape, infographic grid.
- `infographics.py` - simple animated infographic primitives: bar chart and label box.
- `motion.py` - camera transform, parallax offset, easing, and fade/slide helpers.
- `animation.py` - lightweight keyframe timeline, easing functions, track evaluation, and choreography helpers (`enter`, `exit`, `move_to`, `gesture_at`, camera cut marks/events).
- `asset_library.py` - reusable procedural asset registry/factory for props (`desk`, `laptop`, `phone`, `chart_board`, `map_pin`, `microphone`, `document`), scene templates (`office`, `city`, `landscape`, `infographic`), and style presets.
- `quality.py` - basic model-free frame checks: brightness, contrast, edge density, empty-space ratio, center-of-mass/rule-of-thirds offset, warnings.
- `demo_render.py` - original deterministic 3s demo (1280x720, 30fps) with 2 characters, office environment, camera/parallax, and infographic overlay.
- `demo_advanced.py` - advanced deterministic 5s demo (1280x720, 30fps) showing 3 characters, walk/gesture choreography, scene/background, props, infographic overlay, and camera motion/cut marks.
- `demo_mesh.py` - deterministic 4s mesh-deformation demo (1280x720, 30fps) showing 2D LBS mesh-deformed character movement.

## Run demos

From the repository root:

```bash
python -m documentary_factory.visual.demo_render
python -m documentary_factory.visual.demo_advanced
python -m documentary_factory.visual.demo_mesh
```

Outputs:

- `documentary_factory/visual/demo_output/demo_frame.png`
- `documentary_factory/visual/demo_output/demo.mp4`
- `documentary_factory/visual/demo_output/advanced_demo.png`
- `documentary_factory/visual/demo_output/advanced_demo.mp4`
- `documentary_factory/visual/demo_output/mesh_demo.png`
- `documentary_factory/visual/demo_output/mesh_demo.mp4`

## Dependencies

Runtime dependencies used by this package:

- Python 3.x
- `skia-python`
- `Pillow`
- `numpy`
- `ffmpeg` available on PATH

Verified in this workspace with Python 3.14.7, skia-python 144.1, Pillow 11.3.0, numpy 2.5.2, and ffmpeg 9.1.

## Design notes

- **Deterministic:** rendering is parameter-driven; demos use fixed scene parameters and frame time.
- **Model-free:** all visuals are procedural drawing operations.
- **Modular rig:** characters support `puppet` (rigid segments) and `mesh` (2D LBS mesh deformation) modes with the same pose/expression API. Poses/expressions are data structures; walk/gesture timing is driven by deterministic phase/time.
- **Composable assets:** props and scene templates are plain draw functions registered in `AssetLibrary`, making them reusable across scenes.
- **Quality checks are heuristics:** `quality.py` uses simple image statistics, not semantic understanding.

## Limitations (honest)

- **2D LBS mesh deformation, not 3D skeletal mesh/production DCC rig:** `mesh` mode provides deterministic 2D triangular meshes, bone hierarchy, linear blend skinning weights, and pose-driven deformation for head/torso/limbs. It is not a full 3D skeletal system, has no inverse kinematics, no physics, no advanced weight painting tools, and no DCC-style rigging/editor workflow. The default `puppet` mode remains rigid-segment drawing.
- **No physics/collision:** walk cycles are scripted kinematics, not physically simulated locomotion or foot planting.
- **Simple choreography:** timeline/camera-cut helpers are lightweight data/evaluation utilities, not a full animation editor or graph solver.
- **Procedural look:** assets are intentionally simple geometric primitives for deterministic, dependency-light rendering; they are not production art assets.
- **Text/font variance:** text measurement/rendering uses Skia/font APIs available in the installed environment; exact glyph metrics can vary across platforms/font availability.
- **Quality heuristics:** flat backgrounds can trigger `large_empty_space` warnings even when composition is acceptable.

## Issues / caveats

- The demos write raw RGBA frames to ffmpeg stdin; ffmpeg must be installed and accessible as `ffmpeg`.
- `demo_advanced.py` is a heavier render than `demo_render.py` (150 frames) and takes longer to encode.
- Camera cut marks are metadata/choreography markers in the animation timeline; the demo reflects them in overlay labels but does not perform non-linear video editing.