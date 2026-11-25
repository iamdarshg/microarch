"""Excellon drill census: holes per tool, and which via classes the board has.

WHY THIS IS A SEPARATE CHECK

"HDI is mandatory" is a claim in `docs/fab-notes.md`, and the only thing that
proves it is the drill file: a 0.100 mm tool with hundreds of hits is a laser
microvia process; a board with only 0.300 mm hits is an ordinary through-hole
board and the stackup description would be wrong. The earlier `fab/` package was
built from a board with no vias at all, so this census is also what establishes
that `via_in_pad.py` actually reached the output rather than only the `.kicad_pcb`.

Parsed from the Excellon file with a real state machine rather than a regex over
the whole text: in Excellon a coordinate line belongs to the most recent `Tnn`
tool selection, and a naive regex silently attributes every hole to the last
tool listed.
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def census(path):
    with io.open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    tools = {}
    for m in re.finditer(r"^T(\d+)C([\d.]+)", text, re.M):
        tools["T" + m.group(1)] = float(m.group(2))
    counts = {}
    cur = None
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r"^T(\d+)$", s)
        if m:
            cur = "T" + m.group(1)
            counts.setdefault(cur, 0)
            continue
        if cur and re.match(r"^X[-0-9.]+Y[-0-9.]+", s):
            counts[cur] = counts.get(cur, 0) + 1
    return tools, counts


def main(argv):
    fab = argv[0] if argv else os.path.join(ROOT, "fab")
    total = 0
    micro = 0
    for name in ("small-board-PTH.drl", "small-board-NPTH.drl"):
        p = os.path.join(fab, name)
        if not os.path.exists(p):
            print("%s missing" % name)
            continue
        tools, counts = census(p)
        print("%s" % name)
        for t in sorted(counts, key=lambda k: tools.get(k, 0)):
            n = counts[t]
            if n == 0:
                continue
            dia = tools.get(t, 0.0)
            tag = "  <- laser microvia" if abs(dia - 0.1) < 1e-6 else ""
            print("   T%-3s %6.3f mm  %5d holes%s" % (t[1:], dia, n, tag))
            total += n
            if abs(dia - 0.1) < 1e-6:
                micro += n
            elif abs(dia - 0.2) < 1e-6:
                micro += n
    print("\ntotal holes: %d   of which 0.10/0.20 mm: %d" % (total, micro))
    if micro == 0:
        print("NO MICROVIAS IN THE DRILL FILE -- the HDI claim is not backed "
              "by the output")
        return 1
    print("HDI claim is backed by the drill file")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))