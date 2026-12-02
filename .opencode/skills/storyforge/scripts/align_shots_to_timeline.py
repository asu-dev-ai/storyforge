#!/usr/bin/env python3
"""Align shots.json windows to timeline.json and make them contiguous.

Concatenated shot videos have no timeline gaps, so we expand/shift shot
windows to be contiguous from 0..total_s while ensuring each shot covers
its referenced line audio window.
"""
from __future__ import annotations
import json, argparse

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shots_json")
    ap.add_argument("timeline_json")
    ap.add_argument("--pad", type=float, default=0.06)
    args = ap.parse_args()

    shots_doc = json.load(open(args.shots_json, encoding="utf-8"))
    tl = json.load(open(args.timeline_json, encoding="utf-8"))
    lines = tl.get("lines", [])
    by_id = {l["id"]: l for l in lines}
    shots = shots_doc.get("shots", [])
    total = float(tl.get("total_s", 0.0))

    # First pass: desired windows covering their lines
    desired = []
    for i, s in enumerate(shots):
        lid = s.get("line_id")
        line = by_id.get(lid)
        if line:
            start = max(0.0, float(line["start_s"]) - args.pad)
            end = float(line["end_s"]) + args.pad
        else:
            dur = max(0.2, float(s.get("t1", 0)) - float(s.get("t0", 0)))
            prev_end = desired[-1][1] if desired else 0.0
            start, end = prev_end, prev_end + dur
        desired.append([start, end])

    # Make contiguous and covering total
    if shots:
        desired[0][0] = 0.0
        # ensure each end covers line and extends to next start boundary
        for i in range(len(shots)-1):
            lid = shots[i].get("line_id")
            line = by_id.get(lid)
            line_end = float(line["end_s"]) + args.pad if line else desired[i][1]
            next_lid = shots[i+1].get("line_id")
            next_line = by_id.get(next_lid)
            next_start = max(0.0, float(next_line["start_s"]) - args.pad) if next_line else desired[i+1][0]
            boundary = (line_end + next_start) / 2.0
            # boundary must be after line_end and before/at next_start+?
            boundary = max(boundary, line_end)
            boundary = max(boundary, desired[i][0] + 0.2)
            desired[i][1] = boundary
            desired[i+1][0] = boundary
        # last shot ends at total
        last_lid = shots[-1].get("line_id")
        last_line = by_id.get(last_lid)
        last_end = float(last_line["end_s"]) + args.pad if last_line else desired[-1][1]
        desired[-1][1] = max(total, last_end, desired[-1][0] + 0.2)

        # second pass: ensure no shot starts before previous and all cover line
        for i in range(len(shots)):
            if i>0 and desired[i][0] < desired[i-1][1]:
                desired[i][0] = desired[i-1][1]
            if desired[i][1] <= desired[i][0]:
                desired[i][1] = desired[i][0] + 0.2
            lid = shots[i].get("line_id")
            line = by_id.get(lid)
            if line:
                need_end = float(line["end_s"]) + args.pad
                if desired[i][1] < need_end:
                    # push this end out; shift next shots
                    shift = need_end - desired[i][1]
                    for j in range(i, len(shots)):
                        desired[j][1] += shift
                        if j>i: desired[j][0] += shift
        # normalize last to total if grew
        total2 = max(total, desired[-1][1])
        desired[-1][1] = total2

    for s, (a,b) in zip(shots, desired):
        s["t0"] = round(a, 3)
        s["t1"] = round(b, 3)
    shots_doc["duration_s"] = round(desired[-1][1], 3) if desired else shots_doc.get("duration_s", 0)
    json.dump(shots_doc, open(args.shots_json, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"aligned {len(shots)} shots contiguously to {args.timeline_json}")

if __name__ == "__main__":
    main()
