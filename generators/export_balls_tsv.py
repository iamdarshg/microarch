"""Export the ball map as a flat TSV, sorted by physical position.

Easier to grep and read than the JSON, and the sort order (row-major) is the
order a person reads a BGA pinout, which is what fanout planning needs.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "research", "rk3562", "ball_map.json")
OUT = os.path.join(ROOT, "research", "rk3562", "balls.tsv")

balls = json.load(open(SRC, encoding="utf-8"))
balls.sort(key=lambda b: (b["row"], b["col"]))

with open(OUT, "w", encoding="utf-8", newline="") as f:
    f.write("ball\tzone\tx\ty\tcls\tpin\n")
    for b in balls:
        f.write(f"{b['ball']}\t{b['zone']}\t{b['x']}\t{b['y']}\t"
                f"{b['cls']}\t{b['pin']}\n")
print("wrote", OUT, len(balls), "balls")
