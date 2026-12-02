"""
storyforge time_fit.py — cue the voice lines on the master timeline.

Given a set of voice line WAVs and the script with speaker tags, produce a
`timeline.json` mapping each line to:
  - start_s      (absolute time)
  - end_s
  - duration_s
  - speaker
  - text
  - wav_path

Rules:
  - First line starts at `lead_in_s` (default 0.35 s — so the viewer sees the
    opening frame before narration begins).
  - Each subsequent line starts at the previous end + `gap_s` (default 0.26 s
    for a natural breathing cadence).
  - Chapter-card slots take `card_hold_s` (default 1.5 s) and carry no WAV.

Usage:
    python3 time_fit.py <script.json> <voices_dir> <timeline.json>
                        [--lead-in 0.35] [--gap 0.26] [--card-hold 1.5]

script.json shape (produced by the master prompt Stage 5):
{
  "lines": [
    {"id": "n1", "speaker": "NARRATOR", "text": "Paris. Nineteen twenty-five."},
    {"id": "n2", "speaker": "NARRATOR", "text": "..."},
    {"id": "b1", "speaker": "BUYER", "text": "How much?"},
    {"id": "card_1", "speaker": "__CARD__", "text": "THE IDEA"},
    ...
  ]
}
"""
from __future__ import annotations
import os
import sys
import json
import argparse
import soundfile as sf


def duration_of(wav_path: str) -> float:
    info = sf.info(wav_path)
    return info.frames / info.samplerate


def fit_timeline(script_path: str, voices_dir: str,
                 lead_in: float = 0.35, gap: float = 0.26,
                 card_hold: float = 1.5) -> dict:
    script = json.load(open(script_path))
    out_lines = []
    cursor = lead_in
    for L in script["lines"]:
        lid = L["id"]
        speaker = L.get("speaker", "NARRATOR")
        text = L.get("text", "")
        if speaker == "__CARD__":
            # chapter card — no voice, fixed hold
            out_lines.append({
                "id": lid, "speaker": speaker, "text": text,
                "wav_path": None,
                "start_s": round(cursor, 3),
                "end_s": round(cursor + card_hold, 3),
                "duration_s": card_hold,
            })
            cursor += card_hold + gap
            continue
        # find WAV
        candidates = [
            os.path.join(voices_dir, f"{lid}.wav"),
            os.path.join(voices_dir, f"{lid}.mp3"),
        ]
        wav_path = next((p for p in candidates if os.path.exists(p)), None)
        if not wav_path:
            raise FileNotFoundError(
                f"No voice file for line '{lid}' — looked for "
                f"{', '.join(candidates)}")
        dur = duration_of(wav_path)
        out_lines.append({
            "id": lid, "speaker": speaker, "text": text,
            "wav_path": os.path.abspath(wav_path),
            "start_s": round(cursor, 3),
            "end_s": round(cursor + dur, 3),
            "duration_s": round(dur, 3),
        })
        cursor += dur + gap
    total = cursor
    return {
        "total_s": round(total, 3),
        "lines": out_lines,
        "lead_in_s": lead_in,
        "gap_s": gap,
        "card_hold_s": card_hold,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script_json")
    ap.add_argument("voices_dir")
    ap.add_argument("out_timeline")
    ap.add_argument("--lead-in", type=float, default=0.35)
    ap.add_argument("--gap", type=float, default=0.26)
    ap.add_argument("--card-hold", type=float, default=1.5)
    args = ap.parse_args()

    timeline = fit_timeline(args.script_json, args.voices_dir,
                             lead_in=args.lead_in,
                             gap=args.gap,
                             card_hold=args.card_hold)
    with open(args.out_timeline, "w") as f:
        json.dump(timeline, f, indent=2)
    print(f"[storyforge] wrote {args.out_timeline}")
    print(f"[storyforge] total length: {timeline['total_s']:.2f}s "
          f"({len(timeline['lines'])} lines)")
    for L in timeline["lines"]:
        tag = "[CARD]" if L["speaker"] == "__CARD__" else L["speaker"]
        print(f"  {L['start_s']:6.2f} -> {L['end_s']:6.2f}  "
              f"{tag:<10}  {L['text'][:60]}")


if __name__ == "__main__":
    main()
