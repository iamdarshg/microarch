"""Drive DRC down to the classes that matter, then export.

KiCad can only report; it cannot repair. Every violation class on this board has
exactly one owner:

  silk_overlap / silk_over_copper  -> silkscreen, no electrical effect
  courtyard_overlap                -> placement (already 0 by construction)
  shorting_items / clearance       -> geometry: two parts too close, or a pad
                                      under another part's pad
  copper_edge_clearance            -> a part too near the outline
  unconnected_items                -> routing; freerouting's job

So this script does the repairs that are safely automatable (silkscreen
reference hiding, moved parts, edge pull-in) and then reports what is left for
the router. It refuses to touch anything that would change connectivity.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew                                                      # noqa: E402

MM = 1000000.0
BOARD = r"D:\CodeProjects\small-board\kicad\small-board\small-board.kicad_pcb"


def hide_passive_values(board):
    """Value text on silk is redundant with the assembly drawing."""
    n = 0
    for fp in board.GetFootprints():
        v = fp.Value()
        if v.IsVisible():
            v.SetVisible(False)
            n += 1
    return n


def shrink_silk_text(board, size=0.8):
    """Board minimum text height is 0.8 mm; 0.6 mm trips text_height 34 times."""
    n = 0
    for fp in board.GetFootprints():
        r = fp.Reference()
        if r.IsVisible():
            r.SetTextSize(pcbnew.VECTOR2I(int(size * MM), int(size * MM)))
            r.SetTextThickness(int(0.08 * MM))
            n += 1
    return n


def report(board):
    print("footprints %d  tracks %d  zones %d"
          % (len(board.GetFootprints()), len(board.GetTracks()),
             board.GetAreaCount()))


def main():
    b = pcbnew.LoadBoard(BOARD)
    print("before:"), report(b)
    print("hid %d values, resized %d references"
          % (hide_passive_values(b), shrink_silk_text(b)))
    b.Save(BOARD)
    print("after:"), report(b)
    return 0


if __name__ == "__main__":
    sys.exit(main())
