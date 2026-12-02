# extract-style guide

The optional "drop any reference video, generate in that style" mode. How it actually works, what it does well, what it doesn't.

## The pipeline

```
reference.mp4
      │
      ▼
┌─────────────────────────────┐
│ ffmpeg extracts 8 keyframes │   (evenly spaced across duration)
└─────────────────────────────┘
      │
      ▼
┌─────────────────────────────┐
│ Pillow + numpy compute      │
│ automatic style features:   │
│  - top 8 dominant colours   │
│  - mean brightness          │
│  - mean saturation          │
│  - warm vs cool bias        │
│  - edge density → ink width │
└─────────────────────────────┘
      │
      ▼
┌─────────────────────────────┐
│ Seed a DRAFT style profile  │   (profiles/user_style.json)
│ with the measured values +  │
│ reasonable defaults for     │
│ the parts images can't say  │
│ (head_radius, snap_strength)│
└─────────────────────────────┘
      │
      ▼
┌─────────────────────────────┐
│ Claude (agent running this  │   ← this is you, if you're the agent
│ skill) OPENS each frame     │
│ and refines the draft by    │
│ looking at proportions,     │
│ motion feel, exact colours  │
└─────────────────────────────┘
      │
      ▼
┌─────────────────────────────┐
│ Renderer loads the refined  │
│ profile via STORYFORGE_PROFILE│
│ and renders in that style   │
└─────────────────────────────┘
```

## What the script sets automatically

| Feature | Measured from | Mapped to |
|---|---|---|
| Palette | Pillow `.quantize(16)` → top 8 colours | `accent_red`, `accent_gold`, `accent_cream` (best matches) |
| Brightness mean | luminance of downsampled frames | `ambient_night` (`#4A5A9A` if <0.35, `#9AA0B0` if day) |
| Brightness → bloom | | `bloom_strength` (0.42 night, 0.25 day) |
| Brightness → vignette | | `vignette_strength` (0.64 night, 0.42 day) |
| Saturation mean | HSV-ish calc | `grade_saturation`, `grade_contrast` |
| Warmth | (R+G/2) - B | metadata only; useful for the agent to see |
| Edge density | Pillow FIND_EDGES → fraction of >40 pixels | `ink_width` (3.5 thin / 5.0 medium / 6.5 thick) |

## What the script CANNOT measure, and you have to look at the frames for

| Field | Why it needs human eyes |
|---|---|
| `head_radius` | Edge detection sees heads AND lamps AND doorknobs. Only a human can confirm the character head size. |
| `body_top` / `body_bottom` / `body_width` | Same reason — needs proportional judgement. |
| `snap_strength` | Requires seeing MOTION, not just static frames. If multiple frames of a pose change are available, look for overshoot. Otherwise default to 1.9 and adjust after the first render. |
| `mouth_hold_frames` | Lip-sync feel. Default 3 is usually right. |
| Confirming the auto-picked accents actually match | The algorithm picks the closest match. If the reference uses a more orange-red than `#C8242C`, swap it. |

## Running extract-style

```bash
python3 scripts/extract_style.py path/to/reference.mp4 ./profiles/my_style.json --frames 8
```

Prints a clear block with the measured features and asks you (the agent) to look at the extracted frames and fill in the remaining fields. The frames land in `./style_work_<reference-filename>/frame_00.png` through `frame_07.png`.

**Workflow as the agent:**

1. Run the command. See the measured features.
2. Open each `frame_NN.png` with the Read tool.
3. For each, note:
   - Is the character head roughly the same proportions as the default? If smaller, drop `head_radius` toward 70-80. If larger, raise to 120-140.
   - Does motion look snappy or smooth? (Easier if there are 2+ frames of the same character mid-pose-change.) Snappy = 1.9+, smooth = 1.4.
   - Does the lip sync feel quick-cutting or held? If held, `mouth_hold_frames=3`. If crisp, 2.
   - Do the auto-detected `accent_red` / `accent_gold` / `accent_cream` actually appear in the frames? If not, swap to closer hex values you can see.
4. Save the updated profile.
5. Tell the user: *"Style profile extracted and refined. Render with `STORYFORGE_PROFILE=./profiles/my_style.json`."*

## When extract-style works well

- Reference is in the **same broad family** as the baked style (flat 2D with outlines + night lighting + character puppets). The script's heuristics map cleanly.
- Reference is **a single consistent style** throughout (not a channel that mixes styles across sections).
- Reference is **at least 60 seconds long** so 8 keyframes land on representative content.

## When extract-style struggles

- **Totally different style family** — watercolour, 3D Pixar, photorealistic, collage, pixel art. The profile will seed reasonable values but the puppet renderer's aesthetic is still flat 2D with ink lines. Set `_style_family` in the profile and warn the user that the output will be "in our style, tuned to match the reference's palette and mood" rather than a true style clone.
- **Reference uses text-heavy or fully-UI compositions.** Edge density spikes from the UI, not from character outlines. Override `ink_width` manually.
- **Reference is all close-ups** or all wide shots. Character proportion inference is biased. Default to 100 and adjust after the first render.
- **Reference has heavy post-processing** (chromatic aberration, grain, filters). The script sees the processed values and the profile may skew.

## Honest limits

The script can match palette, mood, and outline weight reliably. It cannot clone another channel's exact character designs, or copy their specific motion library, or replicate a unique editorial voice. The output is "storyforge, tuned to your reference", not "a perfect forgery."

When the user expects a 1:1 copy, tell them that honestly. If the user's reference is in the baked family, offer to just use the baked profile — that's usually closer than a mediocre extract.

## Iteration

If the first render doesn't match:

- "The characters are too small" → lower `head_radius` by 20-30 OR raise the `scale` in the driver's shot specs.
- "The reds are off" → swap `accent_red` manually to a hex you can see in the reference.
- "Movement feels wrong" → adjust `snap_strength`. More overshoot = snappier. Lower = smoother.
- "Too dark" → raise `ambient_night` toward `#6A7ABA`, drop `vignette_strength` to 0.4, drop `bloom_strength` to 0.3.
- "Too clean" → raise `bloom_strength` to 0.55, raise `vignette_strength` to 0.72.

One field at a time. Re-render one still after each change to see the impact.
