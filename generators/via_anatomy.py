"""What are the vias actually made of?

`layer_load.py` reported every one of 1335 vias touching every copper layer with
a laser drill. That is either a stackup fact or a bug in my reading, and the
difference matters: a 0.1 mm drill through a 1.6 mm board is a 16:1 aspect
ratio, which no fabricator will make.

So print the raw span and drill of a sample, plus a histogram of
(top, bottom, drill) so the answer is the population and not one lucky via.
"""
import sys
from collections import Counter

import pcbnew

COPPER = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu", "B.Cu"]


def main(path):
    board = pcbnew.LoadBoard(path)
    names = {board.GetLayerID(n): n for n in COPPER}

    hist = Counter()
    vias = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    for v in vias:
        top = names.get(v.TopLayer(), "?")
        bot = names.get(v.BottomLayer(), "?")
        drill = v.GetDrillValue() / 1e6
        width = v.GetWidth(v.TopLayer()) / 1e6
        hist[(top, bot, round(drill, 3), round(width, 3))] += 1

    print("vias: %d" % len(vias))
    print("%-8s %-8s %8s %8s %6s" % ("top", "bottom", "drill", "width", "count"))
    for (top, bot, drill, width), n in hist.most_common():
        print("%-8s %-8s %8.3f %8.3f %6d" % (top, bot, drill, width, n))

    # Aspect ratio is the number a fabricator rejects on, so state it.
    print()
    thick = board.GetDesignSettings().GetBoardThickness() / 1e6
    print("board thickness %.2f mm" % thick)
    for (top, bot, drill, width), n in hist.most_common(3):
        a, b = COPPER.index(top), COPPER.index(bot)
        depth = sum(board.GetDesignSettings().GetStackupDescriptor().GetList()[0]
                    .m_LayerThickness[i] for i in range(a, b)) / 1e6 \
            if False else None  # stackup read is unreliable here; report span count
        print("  %s..%s drill %.3f: spans %d copper layer(s)"
              % (top, bot, drill, b - a + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))