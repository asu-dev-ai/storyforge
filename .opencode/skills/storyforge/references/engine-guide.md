# storyforge engine guide

`puppet_engine.py` + `scene_lib.py` are the two files that actually draw frames. The engine is parameterised by a `Theme` dataclass loaded from a style profile JSON; everything per-video lives in a thin **driver script** you write per project.

## The Theme

```python
from puppet_engine import load_theme, THEME

# Load a style profile. Defaults to profiles/paperbillions.json if left alone.
load_theme("profiles/paperbillions.json")

print(THEME.ink_width)        # 6.0
print(THEME.snap_strength)    # 1.9
```

You can also set `STORYFORGE_PROFILE=path.json` in the environment and `puppet_engine.py` will load it automatically. The schema for every field is in `profiles/_schema.md`.

## Writing a per-video driver

A driver is a single Python file that:

1. Loads a theme (or sets `STORYFORGE_PROFILE` and lets the engine load it)
2. Imports scene functions from `scene_lib`
3. Defines the cast as `Puppet()` instances
4. Loads the shot plan and timeline JSONs
5. For each shot, defines a `draw_fn(canvas, t)` and calls `render_shot(...)`
6. Concats shots to produce the video track
7. Calls audio_score + mix_master externally to finish

Skeleton:

```python
import json
from puppet_engine import (
    load_theme, Puppet, render_puppet, render_shot, concat_shots,
    render_chapter_card, rms_mouth_track, lerp, snap_overshoot, cosine_ease,
)
from scene_lib import (
    draw_office_wide, draw_street_night, draw_top_down_table,
    draw_hotel_suite_interior, draw_hotel_closeup_backdrop,
    draw_map_dotted_route, draw_polaroid_overlay,
)

# ---- CAST --------------------------------------------------------------
LUSTIG = Puppet(name="Lustig",
                skin="#E6BE8E", skin_shade="#C99F70",
                outfit="#3B4660", outfit_shade="#2B3348",
                shirt="#F4EFE2", tie="#A8232B",
                hair="slick", hair_color="#1C1B22",
                moustache=True, hanky="#F4EFE2")

BUYER = Puppet(name="Buyer",
               skin="#EBC79C", skin_shade="#CFA677",
               outfit="#7A5A3C", outfit_shade="#5E432B",
               shirt="#F4EFE2", tie="#2F6B4E",
               bowtie=True, hair="bald", hair_color="#8E8E96",
               glasses=True)

# ---- LOAD PLANS --------------------------------------------------------
shots    = json.load(open("shots.json"))["shots"]
timeline = json.load(open("timeline.json"))["lines"]
line_by_id = {L["id"]: L for L in timeline}

# ---- PER-SHOT DRAW -----------------------------------------------------
def shot_draw(shot):
    """Return a draw_fn(canvas, t) for this shot."""
    scene = shot["scene"]
    line = line_by_id.get(shot.get("line_id"))
    mouth_track_cache = None
    if line and line.get("wav_path"):
        mouth_track_cache = rms_mouth_track(line["wav_path"])

    def draw(canvas, t):
        # background scene
        if scene == "office_wide":
            draw_office_wide(canvas, t, puppet_feet=(960, 980))
        elif scene == "street_night":
            draw_street_night(canvas, t, puppet_feet=(960, 960))
        elif scene == "top_down_table":
            draw_top_down_table(canvas, t,
                                show_cash=shot.get("show_cash", False),
                                show_stamp=shot.get("stamp"),
                                stamp_t0=shot.get("stamp_t0", 0))
        elif scene == "hotel_suite_interior":
            draw_hotel_suite_interior(canvas, t)
        elif scene == "hotel_suite_closeup":
            draw_hotel_closeup_backdrop(canvas, t)
        elif scene == "map_dotted_route":
            draw_map_dotted_route(canvas, t,
                                   waypoints=shot.get("waypoints"),
                                   start_t=shot["t0"] + 0.3,
                                   duration=shot.get("route_duration", 3.0))
        # character on top, if the shot specifies one
        who = shot.get("character")
        if who:
            char = {"LUSTIG": LUSTIG, "BUYER": BUYER}[who]
            feet = tuple(shot.get("feet", (960, 980)))
            scale = shot.get("scale", 1.0)
            # mouth from track if available, else from shot spec
            if mouth_track_cache and shot.get("speaker") == who:
                fi = int((t - shot["t0"]) * 30)
                mouth = mouth_track_cache[fi] if 0 <= fi < len(mouth_track_cache) else "closed"
            else:
                mouth = shot.get("mouth", "smile")
            render_puppet(
                canvas, char, feet[0], feet[1], scale=scale,
                face=shot.get("face", 0.0),
                eyes=shot.get("eyes", "dot"),
                mouth=mouth,
                brow=shot.get("brow", 0.0),
                arm_left=shot.get("arm_left", "down"),
                arm_right=shot.get("arm_right", "down"),
                sparkle=shot.get("sparkle", 0),
                sweat=shot.get("sweat", -1),
                light_dir=shot.get("light_dir", -1),
            )
    return draw

# ---- RENDER ------------------------------------------------------------
shot_paths = []
for s in shots:
    out = f"out/shot_{s['id']:02d}.mp4"
    render_shot(s["name"], s["t0"], s["t1"], shot_draw(s), out,
                zoom=(1.0, 1.0 + 0.07),
                focus=tuple(s.get("focus", (960, 540))),
                whip_in=s.get("whip_in", False),
                whip_out=s.get("whip_out", False),
                is_card=(s["scene"] == "black_chapter_card"))
    shot_paths.append(out)

concat_shots(shot_paths, "out/video.mp4")
```

## The puppet rig in one call

```python
render_puppet(canvas, LUSTIG, feet_x=960, feet_y=980,
              scale=1.0,                # 1.0 wide shot, 2.15 close-up
              face=0.0,                 # -1 profile L, 0 straight, +1 profile R
              eyes='half',              # dot / half / wide / closed
              mouth='smirk',            # smile / smirk / flat / o / mid / open
              brow=0.2, brow_tilt=0.1,  # -1..1 each
              arm_left='present',
              arm_right='down',
              tilt=-2.0,                # head tilt in degrees
              bob=0.0, squash=0.0,
              sweat=-1,                 # 0..1 for nervous drop
              light_dir=-1,             # -1 key from left, +1 from right
              rim=None,                 # pale rim colour if facing a lamp
              sparkle=0.4)              # 0..1 for triumph flash
```

For close-ups, set `scale=2.15` and `feet_y=1390` so feet go off-frame and the head sits in the upper third.

For pose transitions, pass an arm as `("from_pose", "to_pose", 0..1)`:

```python
arm_right=("down", "present", snap_overshoot((t - 1.5) / 0.35))
```

## Lighting

Three ingredients, in this order, every night scene:

```python
# 1. Draw the scene flat (full brightness, no shadows)
draw_office_wide(canvas, t)   # already includes its own night pass

# 2. (If drawing your own scene) apply_night_pass with the lights that
#    should cut through the darkness
from puppet_engine import apply_night_pass, add_glow_point, build_cone_path
apply_night_pass(canvas, [
    ('oval', 740, 780, 280, 170, 0.92),         # banker lamp pool
    ('path', build_cone_path(520, 420, 60, 320, 460), 0.9, 24),
    ('oval', 960, 980, 260, 110, 0.65),         # floor spill
    ('oval', puppet_x, puppet_y - 130, 170, 230, 0.78),  # character pool
])

# 3. Visible bulbs: additive glow for the actual light sources
add_glow_point(canvas, 740, 720, 48, '#FFE19B', 0.9)
```

The engine's `render_shot()` runs `finish_frame()` (colour grade + bloom) and `draw_vignette()` automatically on non-card shots after your `draw_fn` returns.

## Lip sync

For any line with audio, call `rms_mouth_track(wav_path)` once per shot to get a per-frame list of `'open' / 'mid' / 'closed'`, then index into it by `int((t - shot_t0) * 30)` inside your draw function (see the driver skeleton above).

## Performance

Roughly 0.15-0.3 s per 1080p frame on one CPU core. For a 2-minute video (3600 frames) that's ~10-18 minutes single-threaded. Split the shot list across multiple processes and run them in parallel:

```bash
python3 driver.py render_shot 0 &
python3 driver.py render_shot 1 &
python3 driver.py render_shot 2 &
wait
```

Then `concat_shots()` joins them lossless with `ffmpeg -c copy`.

## Pitfalls

- **BGR vs RGB.** Skia paints are RGBA. If you pass a BGR triple by mistake, your reds come out blue.
- **Font missing-glyph boxes.** If you see rectangles in rendered text, the font didn't ship with that glyph. Fall back to Liberation, or strip the unsupported characters.
- **Character off-screen on close-ups.** The default `feet_y=980` is a wide-shot position. For close-ups, use `feet_y=1390` so the head sits in the upper third.
- **Camera jitter.** `render_shot()` applies its own camera push — don't also apply a translate inside your `draw_fn`.
- **Wrong scene name.** The linter blocks unknown `scene` values. Check `references/style-guide.md §3` for the allowed set.
