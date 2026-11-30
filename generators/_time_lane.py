"""Time each phase of lane_channel so a slow phase is identified, not guessed.

The first full dry run produced no output for 10 minutes and then vanished with
the job, so the phase timings are measured directly instead of inferred.
"""
import sys
import time

sys.path.insert(0, "generators")

import pcbnew

t0 = time.time()
import lane_channel as LC

print("import      %6.2f s" % (time.time() - t0))
t = time.time()
b = pcbnew.LoadBoard(r"kicad\small-board\small-board.kicad_pcb")
print("load        %6.2f s" % (time.time() - t))
t = time.time()
lanes = LC.lane_ends(b)
print("lane_ends   %6.2f s  (%d lanes)" % (time.time() - t, len(lanes)))
t = time.time()
g = LC.fill_grid(b)
print("fill_grid   %6.2f s  (%d x %d x %d)" % (time.time() - t, g.w, g.h, len(g.layers)))
t = time.time()
chosen = LC.assign(lanes)
print("assign      %6.2f s" % (time.time() - t))
t = time.time()
keep = LC.feasible(g, lanes, chosen)
print("feasible    %6.2f s  (%d of %d)" % (time.time() - t, len(keep), len(lanes)))
for nm in sorted(keep):
    print("   %-9s Y %.2f mm" % (nm, keep[nm] / 1e6))
print("total       %6.2f s" % (time.time() - t0))