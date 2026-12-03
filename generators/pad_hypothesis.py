"""Test the hypothesis for the pad-count change across a router round trip.

Hypothesis, from the pad diff (U501 -120, U1 -60, U601 -17; J401 +12, U203 +28,
U301 +41):

  H1  the writer DROPS pads that carry no net, and
  H2  the writer EXPANDS every through-hole pad into one pad per copper layer.

Both would be silent: the file still loads, the footprint count is unchanged, and
only a per-pad comparison shows it.

This prints, for each affected footprint, the pads with no net and the pads that
are plated-through (which are the ones H2 predicts will multiply).
"""
import sys

import pcbnew

path = sys.argv[1]
board = pcbnew.LoadBoard(path)
edges = sum(1 for d in board.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts)
print("%s\n  footprints %d  pads %d  edge records %d"
      % (path, len(list(board.GetFootprints())),
         sum(len(list(f.Pads())) for f in board.GetFootprints()), edges))

print("\n  ref      pads  no-net  PTH  NPTH  microvia-pads")
for fp in sorted(board.GetFootprints(), key=lambda f: str(f.GetReference())):
    pads = list(fp.Pads())
    nonet = sum(1 for p in pads if p.GetNetCode() <= 0)
    pth = sum(1 for p in pads if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH)
    npth = sum(1 for p in pads if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH)
    if nonet or pth or npth:
        print("  %-8s %4d  %5d  %3d  %4d"
              % (str(fp.GetReference()), len(pads), nonet, pth, npth))

total = sum(len(list(f.Pads())) for f in board.GetFootprints())
nonet = sum(1 for f in board.GetFootprints() for p in f.Pads() if p.GetNetCode() <= 0)
pth = sum(1 for f in board.GetFootprints() for p in f.Pads()
          if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH)
print("\n  totals: pads %d  no-net %d  PTH %d" % (total, nonet, pth))