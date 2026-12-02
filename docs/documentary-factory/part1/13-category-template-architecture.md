# 13 — Documentary Category and Template Architecture

## Template model
```text
CategoryTemplate
  ├─ story: structure, hook patterns, chapter patterns, pacing, transitions
  ├─ visuals: style presets, palettes, composition rules, lower-thirds, thumbnails
  ├─ assets: character/env/prop/icon packs
  ├─ motion: camera moves, transitions, chart/text animations
  ├─ audio: music mood, SFX cues, narration pacing
  └─ qa: category-specific checks
```

## Initial categories (config-driven)
History, Biography, True crime, Technology, Business and finance, Geopolitics, Science, Nature and wildlife, Mystery and unsolved cases, Disasters, Military and historical conflicts, Space and astronomy, Engineering and inventions, Corporate investigations, Educational explainers.

Each category gets independent YAML/JSON config under `templates/categories/<slug>/category.yaml`.

## Visual templates per category
2D illustrated, Cinematic 3D, Historical archival collage, Motion graphics, Infographic explainer, Newspaper/editorial illustration, Map-based storytelling, Character-driven storytelling, Mixed documentary, Real-world footage with animated overlays.

## Extensibility
- Templates are data + asset packs + optional renderer hooks.
- New template = add folder + manifest; no core code change required.
- Renderer capabilities declared by adapter; template selects compatible adapter.

## Model-free constraint
- All visuals from procedural graphics, SVG/vector, traditional image processing, 2D rigs, mesh deformation, 3D rendering, reusable assets, code-driven animation, or licensed/user-provided footage. No generative image/video models.