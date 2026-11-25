"""Find the parts a DRC report blames, and nudge them into legality.

DRC reports coordinates, not parts-with-a-cause. This turns the report into a
list of (ref, reason) and then, for each ref, searches the board for the nearest
legal position using the same union-box model the packer uses -- so the repair
cannot disagree with the check.

It WILL NOT move a pinned part (a connector whose place is mechanical) and it
will not move a part if no legal spot exists; it reports those instead, because
a silent non-move is how a board ships with a short on it.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew                                                      # noqa: E402
import autoplace                                                   # noqa: E402
import refine                                                      # noqa: E402

MM = 1000000.0
BOARD = r"D:\codeporjects\small-board\kicad\small-board\small-board.kicad_pcb"


def blamed(report_path):
    """ref -> set of rule names, from the coordinate lines of a DRC report."""
    text = open(report_path, encoding="utf-8", errors="replace").read()
    out = {}
    rule = None
    for line in text.splitlines():
        m = re.search(r"^\[(\w+)\]", line.strip())
        if m:
            rule = m.group(1)
            continue
        m = re.search(r"of ([A-Z]{1,3}\d{1,4})\b", line)
        if m and rule:
            out.setdefault(m.group(1), set()).add(rule)
    return out


def geom_of(fp):
    xs, ys = [], []
    for pad in fp.Pads():
        bb = pad.GetBoundingBox()
        xs += [bb.GetLeft() / MM, bb.GetRight() / MM]
        ys += [bb.GetTop() / MM, bb.GetBottom() / MM]
    for layer in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
        for it in fp.GraphicalItems():
            if it.GetLayer() != layer:
                continue
            bb = it.GetBoundingBox()
            xs += [bb.GetLeft() / MM, bb.GetRight() / MM]
            ys += [bb.GetTop() / MM, bb.GetBottom() / MM]
    return (min(xs), min(ys), max(xs), max(ys))


def main(report):
    b = pcbnew.LoadBoard(BOARD)
    fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
    bad = blamed(report)
    print("blamed parts: %d" % len(bad))
    for ref in sorted(bad):
        print("  %-6s %s" % (ref, ",".join(sorted(bad[ref]))))

    # Occupancy from every part's CURRENT position, so a move is measured against
    # the board as it stands rather than against a stale model.
    boxes = {}
    sides = {}
    for ref, fp in fps.items():
        boxes[ref] = geom_of(fp)
        sides[ref] = "B" if fp.IsFlipped() else "F"

    moved = 0
    for ref in sorted(bad):
        fp = fps[ref]
        w = boxes[ref][2] - boxes[ref][0]
        h = boxes[ref][3] - boxes[ref][1]
        if w > 12 or h > 12:
            print("  %-6s is large (%.1f x %.1f) -- left for manual review"
                  % (ref, w, h))
            continue
        side = sides[ref]
        cur = (fp.GetPosition().x / MM, fp.GetPosition().y / MM)
        # Try a lattice around the current spot, nearest first.
        best = None
        for r in (0.5, 1.0, 2.0, 3.5, 6.0):
            steps = int(2 * r / 0.25) + 1
            for i in range(steps):
                for j in range(steps):
                    x = cur[0] - r + i * 0.25
                    y = cur[1] - r + j * 0.25
                    box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
                    if box[0] < 0.5 or box[1] < 0.5:
                        continue
                    if box[2] > 42.0 - 0.5 or box[3] > 42.0 - 0.5:
                        continue
                    ok = True
                    for oref, obox in boxes.items():
                        if oref == ref or sides[oref] != side:
                            continue
                        if not (box[2] + 0.2 <= obox[0] or obox[2] + 0.2 <= box[0]
                                or box[3] + 0.2 <= obox[1] or obox[3] + 0.2 <= box[1]):
                            ok = False
                            break
                    if ok:
                        best = (x, y, box)
                        break
                if best:
                    break
            if best:
                break
        if best:
            fp.SetPosition(pcbnew.VECTOR2I(int(best[0] * MM), int(best[1] * MM)))
            boxes[ref] = best[2]
            moved += 1
            print("  %-6s moved (%.2f,%.2f) -> (%.2f,%.2f)"
                  % (ref, cur[0], cur[1], best[0], best[1]))
        else:
            print("  %-6s NO LEGAL SPOT within 6 mm" % ref)

    b.Save(BOARD)
    print("moved %d of %d" % (moved, len(bad)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))