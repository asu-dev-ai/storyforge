# storyforge style profile schema

Every field in `paperbillions.json` (and every profile written by
`extract_style.py`) corresponds to a parameter on the `Theme` dataclass in
`puppet_engine.py`. Unknown fields are ignored with a warning.

## Palette

| Field | Type | Default | Notes |
|---|---|---|---|
| `ink` | `[R, G, B]` | `[24, 22, 27]` | The one uniform outline colour on everything. |
| `ink_width` | float | `6.0` | Outline thickness in px at 1080p. 3.5 = thin, 5.0 = medium, 6.5 = thick. |
| `accent_red` | hex | `#C8242C` | The one red: circles, strings, stamps, key labels, polaroid ring. |
| `accent_gold` | hex | `#F2C14E` | Lower-third bar, lamp glow, counters. |
| `accent_lime` | hex | `#B8F04A` | Pop labels, "the strange part" callouts. |
| `accent_cream` | hex | `#FFF6DC` | Paper cards, handwriting on chapter cards. |

## Lighting

| Field | Type | Default | Notes |
|---|---|---|---|
| `ambient_night` | hex | `#4A5A9A` | Colour of the multiply pass that darkens night sets. |
| `bloom_strength` | 0-1 | `0.42` | Bloom intensity in the finish pass. 0.0 to disable. |
| `bloom_blur_sigma` | px | `20.0` | Bloom softness. Higher = dreamier. |
| `vignette_strength` | 0-1 | `0.64` | Corner darkening. |
| `vignette_inner` | 0-1 | `0.42` | Where the vignette starts to fall off from centre. |
| `grade_saturation` | 0-2 | `0.94` | Colour grade saturation. <1 = desaturated. |
| `grade_contrast` | 0-2 | `0.97` | Grade contrast. |
| `grade_lift` | 0-1 | `0.012` | Shadow lift. |

## Character proportions

All measured in world units at scale=1. The feet of a character sit at
(feet_x, feet_y); everything above is negative Y.

| Field | Type | Default | Notes |
|---|---|---|---|
| `head_radius` | px | `100` | Reference 70-140. |
| `body_top` | px | `-345` | Top of body pill relative to feet. |
| `body_bottom` | px | `-128` | Bottom of body pill. |
| `body_width` | px | `84` | Half-width of the pill. |
| `body_corner` | px | `66` | Pill corner radius. |
| `shoulder_offset_x` | px | `-56` | Left shoulder x offset from centre. |
| `shoulder_offset_y` | px | `54` | Shoulder y offset below body_top. |
| `head_offset_y` | px | `-74` | Head centre y offset above body_top. |
| `stroke_character_min` | px | `5.2` | Minimum ink width when character scales up. |
| `stroke_character_scale` | px | `4.0` | Divisor: effective stroke = max(min, scale/char_scale). |

## Animation feel

| Field | Type | Default | Notes |
|---|---|---|---|
| `snap_strength` | float | `1.9` | Overshoot of `snap_overshoot()`. 1.4 = smoother Disney, 1.9 = snappy Paper-Billions, 2.4 = cartoon-rubber. |
| `pop_peak` | float | `1.15` | Peak scale of pop-in before settle. 1.1-1.25 is the sweet spot. |
| `idle_bob_amplitude` | px | `3.0` | How much characters bob at idle. |
| `blink_period` | s | `2.7` | How often characters blink. |
| `mouth_hold_frames` | frames | `3` | How many frames a mouth shape must hold before swapping. 2 = crisp, 3 = cutout-puppet. |

## Fonts

| Field | Type | Default | Notes |
|---|---|---|---|
| `font_hand` | filename | `CaveatBrush-Regular.ttf` | Hand lettering for chapter cards and polaroid payoff. |
| `font_label` | filename | `Kalam-Bold.ttf` | Pop labels, lower thirds, in-world text. |
| `font_marker` | filename | `PermanentMarker-Regular.ttf` | Stamps (SOLD, DENIED, TOP SECRET). |

If a font file isn't present the engine falls back to Liberation Serif Bold,
Liberation Sans Bold, Liberation Sans Bold respectively. The look will be
close but not identical.

## Camera

| Field | Type | Default | Notes |
|---|---|---|---|
| `camera_push_default` | 0-1 | `0.07` | Default zoom delta across a shot (1.0 to 1.07). |
| `whip_blur_sigma` | px | `34.0` | Horizontal motion blur strength during whip transitions. |

## Fields that live only in the profile (not on Theme)

Anything prefixed with `_` is metadata for humans and the agent.

| Field | Notes |
|---|---|
| `_style_family` | Short label for which family this profile belongs to. |
| `_notes` | Freeform notes. |
| `_extracted_from` | Video path if the profile came from `extract_style.py`. |
| `_auto_features` | Automatic measurements from extract_style. |
| `_detected_palette` | Top 8 hex colours detected across reference frames. |
