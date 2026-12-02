"""
storyforge extract_style.py — the "push to the absolute limit" mode.

Takes a reference video. Pulls N evenly spaced keyframes with ffmpeg,
computes automatic style features (dominant palette, outline density,
average brightness, saturation, warm/cool bias), writes a DRAFT style
profile JSON seeded with those heuristics, and prints a prompt the
agent running the skill (Claude Code) should use to look at the frames
and refine the draft.

Usage:
    python3 extract_style.py <reference.mp4> <out_profile.json>
                                [--frames N]
                                [--work-dir ./style_work]

The output is a style_profile.json the renderer consumes via:
    STORYFORGE_PROFILE=./out_profile.json python3 puppet_engine.py probe

Design note: the script does the parts a script can do on its own
(ffmpeg + OpenCV colour analysis). Shape, character proportion, and
motion feel need a human or Claude Vision to look at the actual
frames — the script prints the exact questions to answer and the
JSON block to fill in.
"""
from __future__ import annotations
import os
import sys
import json
import shutil
import argparse
import subprocess
from collections import Counter

import numpy as np


# ---- ffmpeg helpers -------------------------------------------------------

def probe_duration(video: str) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", video],
        capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def extract_frames(video: str, work_dir: str, n_frames: int) -> list[str]:
    os.makedirs(work_dir, exist_ok=True)
    duration = probe_duration(video)
    # evenly spaced, with 1s headroom at either end
    times = [max(1.0, min(duration - 1.0,
                 duration * (i + 1) / (n_frames + 1)))
             for i in range(n_frames)]
    out_paths = []
    for i, t in enumerate(times):
        out = os.path.join(work_dir, f"frame_{i:02d}.png")
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error",
             "-ss", f"{t:.3f}", "-i", video,
             "-frames:v", "1", "-vf", "scale=1280:-2", out],
            check=True)
        out_paths.append(out)
    return out_paths


# ---- colour analysis (no OpenCV dependency — use Pillow + numpy) ----------

def quantise_palette(frame_paths: list[str], k: int = 8) -> list[str]:
    """Pull the k most common colours across all frames, as hex."""
    try:
        from PIL import Image
    except ImportError:
        print("Pillow required. pip install pillow", file=sys.stderr)
        raise
    counter: Counter = Counter()
    for p in frame_paths:
        im = Image.open(p).convert("RGB")
        # downsample for speed, quantise to a web-safe-ish palette
        im = im.resize((200, 112))
        q = im.quantize(colors=16, method=Image.Quantize.FASTOCTREE)
        pal = q.getpalette()
        cnt = Counter(q.getdata())
        for colour_idx, n in cnt.items():
            r, g, b = pal[colour_idx * 3:colour_idx * 3 + 3]
            # bucket into coarse 32-step values to merge near-duplicates
            rb, gb, bb = (r // 32) * 32, (g // 32) * 32, (b // 32) * 32
            counter[(rb, gb, bb)] += n
    top = counter.most_common(k)
    return [f'#{r:02X}{g:02X}{b:02X}' for (r, g, b), _ in top]


def brightness_and_warmth(frame_paths: list[str]) -> dict:
    """Mean brightness, mean saturation, and warm-vs-cool bias across frames."""
    try:
        from PIL import Image
    except ImportError:
        raise
    brightness_vals = []
    sat_vals = []
    warm_vals = []  # (R+Y - B) averaged, >0 is warm
    for p in frame_paths:
        im = np.asarray(Image.open(p).convert("RGB").resize(
            (160, 90))).astype(np.float32) / 255.0
        r, g, b = im[..., 0], im[..., 1], im[..., 2]
        luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
        brightness_vals.append(float(luma.mean()))
        mx = im.max(axis=2); mn = im.min(axis=2)
        sat = np.where(mx > 0, (mx - mn) / (mx + 1e-6), 0)
        sat_vals.append(float(sat.mean()))
        warm_vals.append(float((r.mean() + g.mean() / 2) - b.mean()))
    return {
        "brightness": round(float(np.mean(brightness_vals)), 3),
        "saturation": round(float(np.mean(sat_vals)), 3),
        "warmth": round(float(np.mean(warm_vals)), 3),
    }


def edge_density(frame_paths: list[str]) -> float:
    """Rough proxy for 'how thick are the outlines' — fraction of high-contrast
    pixels averaged across frames. 0.10 = very line-heavy, 0.02 = soft shading."""
    try:
        from PIL import Image, ImageFilter
    except ImportError:
        raise
    scores = []
    for p in frame_paths:
        im = Image.open(p).convert("L").resize((320, 180))
        edges = im.filter(ImageFilter.FIND_EDGES)
        arr = np.asarray(edges)
        scores.append(float((arr > 40).mean()))
    return round(float(np.mean(scores)), 4)


# ---- seed profile builder -------------------------------------------------

def seed_profile(features: dict) -> dict:
    """Map automatic features to a draft Theme profile."""
    brightness = features["stats"]["brightness"]
    warmth = features["stats"]["warmth"]
    sat = features["stats"]["saturation"]
    edge = features["edge_density"]
    palette = features["palette"]

    # outline weight based on edge density
    # edge < 0.025 → thin (3.5), 0.025-0.045 → medium (5), > 0.045 → thick (6.5)
    if edge >= 0.05:
        ink_width = 6.5
    elif edge >= 0.028:
        ink_width = 5.0
    else:
        ink_width = 3.5

    # Is it night-lit?
    is_night = brightness < 0.35
    ambient = '#4A5A9A' if is_night else '#9AA0B0'

    # Bloom stronger for night scenes
    bloom = 0.42 if is_night else 0.25
    vignette = 0.64 if is_night else 0.42

    # Pick accents from the palette heuristically:
    # - cream for cream-like (R>G>B, high brightness)
    # - red for saturated reds (R dominant)
    # - gold for warm yellows (R ~= G, B low)
    def _pick(pred, default):
        for c in palette:
            r = int(c[1:3], 16); g = int(c[3:5], 16); b = int(c[5:7], 16)
            if pred(r, g, b):
                return c
        return default

    accent_red = _pick(
        lambda r, g, b: r > 160 and g < 90 and b < 90,
        '#C8242C')
    accent_gold = _pick(
        lambda r, g, b: r > 180 and g > 140 and b < 120 and abs(r - g) < 90,
        '#F2C14E')
    accent_cream = _pick(
        lambda r, g, b: r > 220 and g > 210 and b > 180,
        '#FFF6DC')

    # Grade adjustments
    grade_saturation = 0.9 if sat > 0.35 else 0.82
    grade_contrast = 1.0 if sat > 0.35 else 0.92

    draft = {
        "ink_width": ink_width,
        "ambient_night": ambient,
        "bloom_strength": bloom,
        "vignette_strength": vignette,
        "grade_saturation": grade_saturation,
        "grade_contrast": grade_contrast,
        "accent_red": accent_red,
        "accent_gold": accent_gold,
        "accent_cream": accent_cream,
        # character proportions — defaults; ask Claude to verify from frames
        "head_radius": 100.0,
        "body_top": -345.0,
        "body_bottom": -128.0,
        "body_width": 84.0,
        # animation feel — reasonable defaults; adjust after viewing
        "snap_strength": 1.9,
        "mouth_hold_frames": 3,

        # metadata for the agent
        "_extracted_from": features.get("video_path"),
        "_auto_features": features["stats"] | {"edge_density": edge},
        "_detected_palette": palette,
    }
    return draft


# ---- main -----------------------------------------------------------------

AGENT_PROMPT = """\
I just extracted {n} keyframes from the reference video into {work_dir}/
and wrote a DRAFT style profile at {profile_out}.

The script set these automatically from image statistics:
  brightness: {brightness}  (<0.35 reads as night, >0.55 reads as day)
  saturation: {saturation}
  warmth:     {warmth}       (positive = warm, negative = cool)
  edge_density: {edge}        (higher = thicker ink outlines)
  detected palette: {palette}

Please OPEN EACH FRAME in order and refine the profile by filling in the
visual judgements the script can't make on its own:

  head_radius        : round-face puppet head radius in px at 1080p.
                       Reference range 70-140. Default 100.
  body_top / body_bottom / body_width : body pill proportions.
                       See profiles/_schema.md for the canonical defaults.
  snap_strength      : 1.4 = smooth (Disney-ish), 1.9 = snappy (Paper Billions).
  mouth_hold_frames  : 2 for crisp lipsync, 3 for cutout-puppet feel.
  accent_red, accent_gold, accent_cream : confirm or swap to better matches.
  ink_width          : confirm the outline thickness feels right.

When done, save the refined JSON back to {profile_out} and tell the user:

  'Style profile extracted and refined. Render with:
   STORYFORGE_PROFILE=<path> python3 scripts/puppet_engine.py probe'

If the reference video is clearly a different style family (e.g. soft
watercolour, sketchy pencil, cutout-paper collage), add a top-level
"_style_family" note so future renders know this profile isn't the baked
Paper-Billions family.
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video", help="Reference video path")
    ap.add_argument("out_profile", help="Where to write the style profile JSON")
    ap.add_argument("--frames", type=int, default=8,
                    help="How many keyframes to extract (default 8)")
    ap.add_argument("--work-dir", default=None,
                    help="Scratch directory for extracted frames")
    args = ap.parse_args()

    video = os.path.abspath(args.video)
    if not os.path.exists(video):
        print(f"ERROR: video not found: {video}", file=sys.stderr)
        sys.exit(1)

    work_dir = args.work_dir or os.path.join(
        os.path.dirname(os.path.abspath(args.out_profile)),
        "style_work_" + os.path.splitext(os.path.basename(video))[0])
    print(f"[storyforge] extracting {args.frames} frames from {video}")
    print(f"[storyforge] work dir: {work_dir}")

    frames = extract_frames(video, work_dir, args.frames)
    print(f"[storyforge] got {len(frames)} frames")

    print(f"[storyforge] analysing palette…")
    palette = quantise_palette(frames, k=8)

    print(f"[storyforge] analysing brightness / saturation / warmth…")
    stats = brightness_and_warmth(frames)

    print(f"[storyforge] analysing edge density…")
    edge = edge_density(frames)

    features = {
        "video_path": video,
        "palette": palette,
        "stats": stats,
        "edge_density": edge,
    }

    draft = seed_profile(features)
    os.makedirs(os.path.dirname(os.path.abspath(args.out_profile)),
                exist_ok=True)
    with open(args.out_profile, "w") as f:
        json.dump(draft, f, indent=2)

    print()
    print(f"[storyforge] wrote DRAFT style profile -> {args.out_profile}")
    print(AGENT_PROMPT.format(
        n=args.frames, work_dir=work_dir,
        profile_out=args.out_profile,
        brightness=stats["brightness"],
        saturation=stats["saturation"],
        warmth=stats["warmth"],
        edge=edge,
        palette=", ".join(palette),
    ))


if __name__ == "__main__":
    main()
