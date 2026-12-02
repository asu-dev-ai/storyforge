# storyforge style guide

The visual grammar every storyforge video follows. Values in this guide are the defaults; a style profile JSON can override them, but if you're writing a driver script by hand, these are what you reach for.

## 1. Grammar (always present)

- **One uniform ink outline.** Colour `#18161B`, width 6 px at 1080p, on every object in the scene — characters, furniture, buildings, cards, documents. No exceptions. Thin inner strokes on details (lapels, seams) are 60-80% of the main width.
- **One accent red (`#C8242C`).** Used ONLY for: wobbly circles, strings and connectors, stamps (SOLD / DENIED / TOP SECRET), key labels, the polaroid ring, the lower-third name underline. Nothing else in the frame is red.
- **Camera NEVER stops moving.** Every non-card shot gets a camera move from the library (push_in / pull_back / pan_right / pan_left / rotate_cw / rotate_ccw / orbit / zoom_punch). The linter blocks any non-card shot without a `camera` field. Static shots look dead.
- **Marks sync to the voice.** A circle, underline or stamp animates onto a specific word, not between words. 8-15 frames of draw-on with a hand-drawn wobble.
- **Two typefaces.** Kalam Bold (typewriter-sturdy) for labels, lower-thirds, documents. Caveat Brush (hand-lettered) for chapter cards and the polaroid payoff. Permanent Marker for stamps.
- **Film texture.** Subtle grain inside the bloom pass, vignette on every non-card shot.
- **Rapid cuts.** Average shot holds 3-4 seconds. **Max 5 seconds** (linter-enforced). Hook can be 2.
- **Night first.** Default lighting is night: multiply a navy darkness over everything, punch holes for lamps / windows / spill, add warm additive glow on the bulb itself, bloom pass softens the brights.

## 2. Beat recipes

| Recipe | What happens |
|---|---|
| **Reveal** | Character pops in with `pop_in()`: 0 → 1.15 → 1.0 overshoot settle. Add a `brush_hit` + subtle whoosh. |
| **Push-in** | Camera zooms 1.0 → 1.07 across the shot with cosine ease. Vignette rises. Breath in before a reveal. |
| **Whip** | Horizontal motion blur on the last 5 frames of the outgoing shot AND the first 4 frames of the incoming. Swooshing whoosh SFX. |
| **Stamp slam** | Stamp scales from 2.4 → 1.0 over 8 frames with `snap_overshoot(k=2.2)`. Camera shakes 0.35 s. Thud SFX + a 2-frame white flash. One or two per video. |
| **Chapter card** | Cut to pure black. Hand-lettered chapter title types on word by word over ~0.6 s. Low boom SFX at entry, music drops to silence (or a drone fills the gap). 1.5 s hold. Cut back to the next scene. |
| **Lower third** | Dark box with gold left bar slides in, name types on at 22 chars/s. Holds 7 s then fades. |
| **Red marker circle** | For the polaroid ending or an in-world highlight. Wobbly red arc draws on in 15 frames. |
| **Sparkle** | On a triumphant grin, an 8-point white star pops at the character's mouth corner. Sharp ding SFX. |
| **Sweat drop** | For nervous characters. A blue teardrop falls on the forehead side opposite the gaze. Reset every ~1 s. |

## 3. Scene types

The scene library ships with these. The shot plan's `scene` field picks one per shot.

| Scene | Palette and props | Primary use |
|---|---|---|
| `office_wide` | Warm-brown striped wall, wainscot, floorboards + red rug, window with night city and reflections, wall clock, framed picture, desk with drawers, banker lamp (green glass, warm bulb), phone. | Default narrator shot. Home base. |
| `hotel_suite_interior` | Richer version of office: ornate carpet, chandelier, larger window. | Period biographies, con-man stories, grander settings. |
| `hotel_suite_closeup` | Blurred version of the suite with a central light pool. Character sits at s=2.15. | Close-up emotional beats. |
| `top_down_table` | Green felt strips top and bottom, cream desk, speckled paper, documents rotated at angles, optional cash stack, optional red stamp. | Paperwork beats — contracts signed, money changing hands, stamps slammed. |
| `street_night` | Dark sky gradient, blurred far city, mid-ground buildings with lit windows, shop front with awning, cobbled sidewalk, central street lamp with visible cone. | Transitions, chases, entrances/exits. |
| `map_dotted_route` | Navy background, faint grid, land-mass shapes, glowing city dots with labels, animated dashed red route between waypoints. | Travel beats, expanding scope, chase geography. |
| `black_chapter_card` | Pure black screen. Hand-lettered title types on centred. | Act boundaries. |
| `polaroid_ending` | Previous frame freezes, shrinks to 0.67, tilts -4°, cream border, white flash fades, red marker ring draws around the hero, handwritten payoff line below. | The closing beat. One per video. |
| `lower_third` | Overlay on any scene: dark box with gold bar, name + subtitle. | First time a character appears. |

## 4. Camera moves (one per non-card shot, no exceptions)

The linter rejects any non-card shot without a `camera` field. Pick one of the eight library moves per shot. Variety across the video — don't use the same move on two consecutive shots.

| Move | Effect | When to use |
|---|---|---|
| `push_in` | Zoom 1.0 → 1.08, ease in-out | Default for narrator shots, reveals, calm beats |
| `pull_back` | Zoom 1.1 → 1.0 | After a reveal, before a chapter card, showing scale |
| `pan_right` | Horizontal camera drift to the right | Introducing a second character on the right |
| `pan_left` | Horizontal camera drift to the left | Returning to a previous character on the left |
| `rotate_cw` | Slight clockwise rotation (0° → 3°) | Tension, chases, unease |
| `rotate_ccw` | Slight counter-clockwise rotation (0° → -3°) | Tilting into a dialogue, warmer intimacy |
| `orbit` | Push + slight rotate combined | Dramatic character reveals, climactic beats |
| `zoom_punch` | Fast zoom 1.0 → 1.15 then settle to 1.08 | Impact beats, stamp slams, revelations |

Rule of thumb for variety: in a 20-shot plan, use at least 5 different camera moves, no move more than 4 times, no two consecutive shots using the same move.

## 5. Puppet characters

Flat cel-shaded round-head puppets with one thick ink outline. All characters share the same rig; only their `Puppet()` spec changes (skin, outfit, hair, hat, moustache, glasses, bowtie, tie colour, hanky).

**Proportions (at scale=1):**
- Head radius: 100 px
- Body: pill, width 168 px, height ~217 px, corner radius 66 px
- Head centre: 74 px above body top
- Legs: two straight ink lines, no feet
- Arms: single curved ink line, small 13-px skin circles for hands
- Shoulder: 56 px either side of centre, 54 px below body top

**Expressions:**
- Eyes: `dot` (default), `half` (smug / confident), `wide` (shocked, whites with pupil), `closed` (happy or blink).
- Mouths: `smile`, `smirk`, `flat`, `o`, `mid`, `open` — plus `track` where the engine derives shapes from the audio RMS envelope.
- Brows: `brow` -1..1 (low to raised), `brow_tilt` -1..1 (angry inner to worried inner).
- Sweat drop on nervous beats, white sparkle on triumph.

**Movement feel:**
- Poses snap with `snap_overshoot()` (strength 1.9) — not smooth drifts.
- Idle bob: 2-3 px sinusoid.
- Blink every ~2.7 s.
- Mouth swaps hold for at least 3 frames (cutout-puppet look).
- Walking: pass `legs=walk_legs((t - t0) * 11)` and `bob=7 * abs(sin((t - t0) * 11))`.
- 3/4 turn via `face=0.0..±1.0` — features slide, far eye narrows.

**Casting rules:**
- 2-4 characters per video.
- Narrator is NEVER an on-screen character.
- Real historical people are drawn as original puppets named after them — invented skin tone, suit colour, hair.
- Never real brand mascots, never copyrighted characters, never recognisable celebrity likenesses.

## 6. Tokens (RGB, used by the engine)

```
Primary palette:
  INK            = #18161B   (one uniform outline)
  INK_WIDTH      = 6.0 px at 1080p

Accents (use sparingly):
  RED            = #C8242C
  GOLD           = #F2C14E
  LIME           = #B8F04A
  CREAM          = #FFF6DC

Night lighting:
  AMBIENT_NIGHT  = #4A5A9A   (multiply colour over scene)
  LAMP_BULB      = #FFE19B   (warm bulb additive glow)
  WINDOW_LIGHT   = #F5D98A   (lit interior windows in city silhouette)

Interior sets (office_wide):
  WALL_BROWN     = #5B4A3C
  WAINSCOT       = #3A2F26
  FLOOR          = #3B2A1E
  RUG            = #7A1F24

Street at night:
  SKY_TOP        = #1A1F3B
  SKY_BOTTOM     = #0A0E20
  ROAD           = #1A1816
  LAMP_POLE      = #2A2420

Map:
  MAP_BG         = #0F1830
  MAP_LAND       = #20335A
  MAP_LAND_OUTL  = #507EB4
  ROUTE_DASH     = #FFC86E
  CITY_GLOW      = #FFECAF
```

## 7. Pacing

- **Cold open (0-10 s):** camera pushes slowly on the opening landmark or first character. Narrator drops one sentence that names a specific person on a specific date.
- **"Here's the strange part" (10-20 s):** flag the counter-intuitive hook. Fast cut. Stamp or lime pop label.
- **Setup (20 s to ~1 min):** concrete numbers, cast reveals with lower thirds.
- **Chapters (bar between acts):** chapter card, 1.5 s hold, resume.
- **Dialogue skits every ~30 s:** two characters, 3-10 word lines each, tight exchange.
- **Climax:** faster shot cuts, stamp on the revealing beat, camera zoom spikes.
- **Callback close (final 15 s):** return to a visual from the opening with new meaning, OR a polaroid ending with red marker circle on the hero and a handwritten payoff line.

## 8. Rules of thumb

- Shot count ≈ `duration_s / 5` photo shots + 1 or 2 vintage / chapter cards per 2 minutes.
- Chapter every 45-90 s of narration.
- Lower third the first time each character speaks.
- Polaroid ending is the final 4-6 seconds.
- Never let the music play through a chapter card — silence with the low boom hits harder.
