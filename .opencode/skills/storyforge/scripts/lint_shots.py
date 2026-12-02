"""
storyforge lint_shots.py — hard-block linter for the shot plan + timeline.

Rejects (exit 1) any plan that would produce a bad render. Every violation
is a BLOCK, not a warning. The driver script should refuse to proceed past
this.

    python3 lint_shots.py <shots.json> --timeline <timeline.json>
                          [--voices-dir <dir>] [--script <text>]

shots.json shape:
{
  "duration_s": 118.0,
  "shots": [
    {
      "id": 1, "line_id": "n1", "t0": 0.35, "t1": 2.75,
      "scene": "street_night", "speaker": "NARRATOR",
      "character": "LUSTIG",      # optional on narrator-only shots
      "camera": "push 1.0->1.07",
      "captions": [{"t": 2.1, "text": "1925"}]
    },
    ...
  ]
}
"""
from __future__ import annotations
import os
import sys
import json
import re
import argparse

MAX_HOLD_S = 5.0
MIN_HOLD_S = 1.2
MAX_GAP_S = 5.0

ALLOWED_SCENES = {
    "office_wide", "hotel_suite_interior", "hotel_suite_closeup",
    "top_down_table", "street_night", "map_dotted_route",
    "black_chapter_card", "polaroid_ending", "lower_third",
}

ALLOWED_CAMERA_MOVES = {
    "push_in", "pull_back", "pan_right", "pan_left",
    "rotate_cw", "rotate_ccw", "orbit", "zoom_punch",
}


def _numbers_in(text: str) -> set[str]:
    if not text:
        return set()
    out = set(re.findall(r"\b\d{2,}\b", text))
    WORDS = {
        "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
        "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
        "eleven": "11", "twelve": "12", "thirteen": "13",
        "fourteen": "14", "fifteen": "15", "sixteen": "16",
        "seventeen": "17", "eighteen": "18", "nineteen": "19",
        "twenty": "20", "thirty": "30", "forty": "40",
        "fifty": "50", "sixty": "60", "seventy": "70",
        "eighty": "80", "ninety": "90",
        "hundred": "100", "thousand": "1000", "million": "1000000",
    }
    toks = re.findall(r"[a-z\-]+", text.lower())
    for tok in toks:
        if tok in WORDS:
            out.add(WORDS[tok])
    return out


def lint(shots_path: str, timeline_path: str | None,
         voices_dir: str | None, script_path: str | None) -> list[str]:
    blocks: list[str] = []
    data = json.load(open(shots_path))
    shots = data.get("shots", [])
    duration = data.get("duration_s")

    if not shots:
        blocks.append(
            "BLOCK_EMPTY_SHOT_LIST — no shots in plan. "
            "At least one shot per line of narration.")
        return blocks

    shots = sorted(shots, key=lambda s: s.get("t0", 0))

    timeline = None
    if timeline_path and os.path.exists(timeline_path):
        timeline = json.load(open(timeline_path))
        tl_lines = {L["id"]: L for L in timeline["lines"]}
    else:
        tl_lines = {}

    script_numbers: set[str] = set()
    if script_path and os.path.exists(script_path):
        txt = open(script_path).read()
        script_numbers = _numbers_in(txt)

    for i, s in enumerate(shots):
        sid = s.get("id", i + 1)
        t0 = float(s.get("t0", 0))
        t1 = float(s.get("t1", t0))
        hold = t1 - t0
        scene = s.get("scene", "")
        line_id = s.get("line_id")
        character = s.get("character")

        # scene name valid?
        if scene and scene not in ALLOWED_SCENES:
            blocks.append(
                f"BLOCK_UNKNOWN_SCENE — shot {sid} uses scene '{scene}' "
                f"which the engine does not provide. "
                f"Allowed: {sorted(ALLOWED_SCENES)}.")

        # camera move required on every non-card shot
        camera = s.get("camera")
        is_card = scene in ("black_chapter_card", "polaroid_ending")
        if not is_card:
            if not camera:
                blocks.append(
                    f"BLOCK_NO_CAMERA_MOVE — shot {sid} has no 'camera' "
                    f"field. Every non-card shot needs a camera move. "
                    f"Allowed: {sorted(ALLOWED_CAMERA_MOVES)}.")
            elif camera not in ALLOWED_CAMERA_MOVES:
                blocks.append(
                    f"BLOCK_UNKNOWN_CAMERA_MOVE — shot {sid} camera "
                    f"'{camera}' is not in the library. "
                    f"Allowed: {sorted(ALLOWED_CAMERA_MOVES)}.")

        # hold too long?
        if hold > MAX_HOLD_S and scene != "polaroid_ending":
            blocks.append(
                f"BLOCK_SHOT_TOO_LONG — shot {sid} holds {hold:.1f}s "
                f"(max {MAX_HOLD_S}s). Split into two shots with a camera "
                f"move or scene change.")
        if 0 < hold < MIN_HOLD_S:
            blocks.append(
                f"BLOCK_SHOT_TOO_SHORT — shot {sid} is {hold:.2f}s long, "
                f"below the minimum readable {MIN_HOLD_S}s.")

        # back-to-back identical scene AND same character on both?
        if i > 0:
            prev = shots[i - 1]
            if (prev.get("scene") == scene
                    and prev.get("character") == character
                    and scene not in ("black_chapter_card",)):
                blocks.append(
                    f"BLOCK_BACK_TO_BACK_SAME_SETUP — shots "
                    f"{prev.get('id', i)} and {sid} share scene '{scene}' "
                    f"AND character '{character}'. Change camera (close-up "
                    f"vs wide), swap speaker, or insert a cut-away.")

            # narration gap
            gap = t0 - float(prev.get("t1", t0))
            if gap > MAX_GAP_S:
                blocks.append(
                    f"BLOCK_NARRATION_GAP — {gap:.1f}s of empty time "
                    f"between shot {prev.get('id', i)} and shot {sid}. "
                    f"Fill with a shot or a chapter card.")

        # line_id must match a timeline entry when timeline provided
        if timeline and line_id and line_id not in tl_lines:
            blocks.append(
                f"BLOCK_UNKNOWN_LINE_ID — shot {sid} references line "
                f"'{line_id}' that isn't in the timeline. Check the master-"
                f"prompt output for a typo.")

        # if timeline provided, shot t0..t1 should wrap the line's audio
        if timeline and line_id and line_id in tl_lines:
            L = tl_lines[line_id]
            if L["speaker"] == "__CARD__":
                continue
            # shot should cover at least 90% of the line
            overlap = min(t1, L["end_s"]) - max(t0, L["start_s"])
            if overlap < 0.9 * L["duration_s"]:
                blocks.append(
                    f"BLOCK_SHOT_AUDIO_MISALIGN — shot {sid} window "
                    f"[{t0}-{t1}] covers only {max(0, overlap):.2f}s of "
                    f"line '{line_id}' (which runs {L['duration_s']}s). "
                    f"Realign the shot window to cover the full line.")

        # caption-vs-script number mismatch
        for cap in s.get("captions", []):
            cap_text = cap.get("text", "")
            cap_nums = _numbers_in(cap_text)
            if (cap_nums and script_numbers
                    and not (cap_nums & script_numbers)):
                blocks.append(
                    f"BLOCK_CAPTION_FACT_MISMATCH — shot {sid} caption "
                    f"'{cap_text}' has number(s) {sorted(cap_nums)} not "
                    f"in the script. Fix caption or script.")

        # voice file present if character+line
        if voices_dir and line_id:
            if (os.path.exists(voices_dir)
                    and not os.path.exists(
                        os.path.join(voices_dir, f"{line_id}.wav"))
                    and not os.path.exists(
                        os.path.join(voices_dir, f"{line_id}.mp3"))):
                if line_id not in tl_lines or (
                        tl_lines.get(line_id, {}).get("speaker") != "__CARD__"):
                    blocks.append(
                        f"BLOCK_MISSING_VOICE — shot {sid} needs the voice "
                        f"file for line '{line_id}' in {voices_dir} — "
                        f"expected {line_id}.wav or .mp3.")

    # first shot must be at or very near t=0
    if shots and shots[0]["t0"] > 0.6:
        blocks.append(
            f"BLOCK_NO_OPENER — first shot starts at "
            f"{shots[0]['t0']:.2f}s. Something should be on screen from "
            f"the first frame. Add a shot covering 0.0-{shots[0]['t0']}s.")

    # min shot rate (not for polaroid_ending which can hold longer)
    if duration:
        rate_cap = duration / MAX_GAP_S
        if len(shots) < rate_cap:
            blocks.append(
                f"BLOCK_MIN_SHOT_RATE — {len(shots)} shots for "
                f"{duration:.1f}s of video (need at least "
                f"{int(rate_cap)}). Add more shots so the image changes "
                f"at least every {MAX_GAP_S:.0f}s.")

    return blocks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shots_json")
    ap.add_argument("--timeline", default=None)
    ap.add_argument("--voices-dir", default=None)
    ap.add_argument("--script", default=None)
    args = ap.parse_args()

    blocks = lint(args.shots_json, args.timeline,
                  args.voices_dir, args.script)
    if not blocks:
        print("Lint passed. No hard blocks. Ready to render.")
        sys.exit(0)
    print(f"Lint FAILED with {len(blocks)} block(s):\n")
    for b in blocks:
        print(f"  • {b}\n")
    print("Do NOT render until every block is resolved.")
    sys.exit(1)


if __name__ == "__main__":
    main()
