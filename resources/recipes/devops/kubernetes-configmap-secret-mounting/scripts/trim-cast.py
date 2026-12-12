#!/usr/bin/env python3
"""Time-warps an asciinema cast of the propagation recording.

Nothing is dropped before the end of the window — compressing instead of
cutting keeps the terminal state consistent (pane borders, scrollback).
The timeline is anchored on real epoch timestamps recorded by the capture
script, not on cast content scanning:

  [rec start .. patch-12s]  fast-forwarded to ~3s  (deploy wait — dead time)
  [patch-12s .. patch+4s]   real time               (baseline + the patch)
  [patch+4s .. flip-4s]     compressed to ~14s      (the kubelet sync wait)
  [flip-4s  .. flip+8s]     real time               (the flip, env/sub frozen)
  anything after flip+8s is dropped (the recording stops there anyway)

The warped cast OVERWRITES the input; the original is kept as .orig.
The page declares this compression next to the GIF.
"""
import json
import sys

cast_path, workdir = sys.argv[1], sys.argv[2]

lines = open(cast_path, encoding="utf-8").read().splitlines()
header = json.loads(lines[0])
events = [json.loads(line) for line in lines[1:] if line.strip()]

def epoch(name):
    return float(open(f"{workdir}/{name}", encoding="utf-8").read().strip())

recstart = epoch("recstart.epoch")
patch = epoch("patch.epoch") - recstart
flip = epoch("flip.epoch") - recstart
end = flip + 8.0

A = max(patch - 12.0, 0.5)   # end of fast-forward / start of baseline
B = patch + 4.0              # end of patch moment / start of wait
C = max(flip - 4.0, B + 1)   # end of wait / start of flip moment
D = end

lead_target = 3.0 if A > 4.0 else A          # fast-forward deploy wait to 3s
wait_target = min(C - B, 14.0)               # cap the wait segment at 14s

# anchors in (original time -> warped time), piecewise linear
anchors = [
    (0.0, 0.0),
    (A, lead_target),
    (B, lead_target + (B - A)),
    (C, lead_target + (B - A) + wait_target),
    (D, lead_target + (B - A) + wait_target + (D - C)),
]

def warp(t):
    for (t0, w0), (t1, w1) in zip(anchors, anchors[1:]):
        if t <= t1:
            rate = (w1 - w0) / (t1 - t0) if t1 > t0 else 1.0
            return w0 + (t - t0) * rate
    return None  # beyond the end — dropped

out = [json.dumps(header)]
kept = dropped = 0
for ev in events:
    if len(ev) < 3 or ev[1] != "o":
        continue
    w = warp(float(ev[0]))
    if w is None:
        dropped += 1
        continue
    ev[0] = round(w, 6)
    out.append(json.dumps(ev, separators=(",", ":")))
    kept += 1

import shutil
shutil.copy(cast_path, cast_path + ".orig")
with open(cast_path, "w", encoding="utf-8") as fh:
    fh.write("\n".join(out) + "\n")

duration = anchors[-1][1]
print(f"patch at cast-time {patch:.1f}s, flip at {flip:.1f}s (real latency {flip - patch:.0f}s)")
print(f"warped duration {duration:.1f}s — kept {kept} events, dropped {dropped} tail events")
