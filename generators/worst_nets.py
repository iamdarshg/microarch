"""Rank nets by how many pads are still isolated.

Why this exists: `route_coverage.py` prints the first 28 nets in board order,
so on this board the nets that actually need work (the power rails) appeared
nowhere in its output while 55 harmless two-pad nets filled the page.  The whole
point of measuring is to rank, so this prints the worst first.

It reads `route_coverage.py --json` rather than duplicating the geometry, so the
two tools cannot disagree about what "joined" means.

    python -X utf8 generators/worst_nets.py [board.kicad_pcb] [count]
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY = sys.executable


def main(argv):
    board = argv[0] if argv else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    count = int(argv[1]) if len(argv) > 1 else 15

    out = subprocess.run(
        [PY, "-u", "-X", "utf8", os.path.join(HERE, "route_coverage.py"),
         board, "--json"],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    # pcbnew prints SWIG leak notices to stderr and a duplicate-image handler
    # line to stdout, so find the JSON object instead of trusting the stream.
    start = out.stdout.find("{")
    if start < 0:
        print("route_coverage produced no JSON", file=sys.stderr)
        return 1
    doc = json.loads(out.stdout[start:])

    rows = doc["rows"]
    rows.sort(key=lambda r: (-(r["pads"] - r["joined"]), -r["pads"]))
    print("%-46s %5s %6s %6s %s" % ("net", "pads", "joined", "miss", "state"))
    for r in rows[:count]:
        print("%-46s %5d %6d %6d %s" % (
            r["net"][-46:], r["pads"], r["joined"],
            r["pads"] - r["joined"], r["state"]))

    missing = sum(r["pads"] - r["joined"] for r in rows)
    print("-- %d nets with 2+ pads, %d pads still isolated, ratsnest %d"
          % (len(rows), missing, doc["ratsnest"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))