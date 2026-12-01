"""Find vias whose layer span is degenerate (same top and bottom layer).

A via must join two different copper layers. A single-layer via is not a via:
KiCad will not drill it usefully, no fab can make it, and DRC's via checks do
not flag it. Found 3 of them on the shipped board against a 470-via census.
"""
import collections
import sys

import pcbnew

BOARD = sys.argv[1] if len(sys.argv) > 1 else \
    r"D:\CodeProjects\small-board\kicad\small-board\small-board.kicad_pcb"

DEPTH = {pcbnew.F_Cu: 0, pcbnew.In1_Cu: 1, pcbnew.In2_Cu: 2, pcbnew.In3_Cu: 3,
         pcbnew.In4_Cu: 4, pcbnew.In5_Cu: 5, pcbnew.In6_Cu: 6, pcbnew.B_Cu: 7}

b = pcbnew.LoadBoard(BOARD)
bad = []
for t in b.GetTracks():
    if t.Type() != pcbnew.PCB_VIA_T:
        continue
    ls = [l for l in t.GetLayerSet().Seq() if l in DEPTH]
    if not ls:
        continue
    lo = [l for l in ls if DEPTH[l] == min(DEPTH[x] for x in ls)]
    hi = [l for l in ls if DEPTH[l] == max(DEPTH[x] for x in ls)]
    if min(DEPTH[x] for x in ls) == max(DEPTH[x] for x in ls):
        p = t.GetPosition()
        bad.append((t.GetNetname(), p.x / 1e6, p.y / 1e6,
                    b.GetLayerName(lo[0]), t.GetDrillValue() / 1e6,
                    t.GetWidth(pcbnew.F_Cu) / 1e6))

print("degenerate vias (top layer == bottom layer): %d" % len(bad))
for net, x, y, L, drill, w in bad:
    print("  %-14s (%.3f, %.3f) on %s  drill %.3f  width %.3f"
          % (net, x, y, L, drill, w))
if bad:
    print("\nset of nets affected:")
    for net, n in collections.Counter(v[0] for v in bad).items():
        print("  %-14s %d" % (net, n))