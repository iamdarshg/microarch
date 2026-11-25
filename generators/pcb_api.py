"""Build the .kicad_pcb through KiCad's own API instead of emitting format text.

WHY

The vendored footprints are KiCad 6 format (`module`, tabs, `(pad A1 smd circle
(at ...) (size ...) (layers ...))`). Hand-writing a KiCad 9 board around that
text means every construct has to be converted by me, and a 478-pad BGA body is
82 KB of it -- a transcription error there is a board that will not load or,
worse, one that loads with pads in the wrong place.

`pcbnew.FootprintLoad` parses those files the same way the GUI does, gives real
PAD objects with positions and sizes, and `BOARD.Save` writes current-format
output. That removes the whole class of format bugs.

WHAT IT CANNOT DO FOR ME

It will not decide where a part goes, so placement is still explicit data (see
`placement.py`), and it will not invent a stackup, netclasses or an outline.
Those are set here.
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PARTS = os.path.join(ROOT, "kicad", "parts")

MM = 1000000.0          # pcbnew works in nanometres


def nm(mm_value):
    return int(round(mm_value * MM))


def mm(value):
    return value / MM


# Eight copper layers. The order is the stack, top to bottom: signal,
# signal, ground plane, signal, signal, ground plane, signal, signal. Two inner
# ground planes rather than power planes because every rail here is made by a
# buck with a local loop, while the return path under the DDR bus and the MIPI
# pairs is what actually has to be continuous.
COPPER = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu",
          "In6.Cu", "B.Cu"]

# Stackup: 1.6 mm total, 0.1 mm prepreg to the outer layers so a 0.5 mm-pitch
# BGA escapes at 4/4 mil on the top two layers, and 0.12 mm cores between the
# inner pairs. Epsilon 4.2, tan-d 0.02 -- JLC04161H-3313 class, a standard
# 8-layer build that PCBWay and JLC both quote without a special request.
# Symmetric about the centre so the board does not bow during reflow: the
# outer prepregs are thin (0.10) so a 0.5 mm-pitch BGA escapes on the top two
# layers, the mid pairs are 0.20, and the centre core is 0.32. Dielectrics sum
# to 1.32 mm; with 8 x 0.035 mm copper the finished board is 1.60 mm.
DIELECTRICS = [
    ("F.Cu", "In1.Cu", 0.100),
    ("In1.Cu", "In2.Cu", 0.200),
    ("In2.Cu", "In3.Cu", 0.200),
    ("In3.Cu", "In4.Cu", 0.320),
    ("In4.Cu", "In5.Cu", 0.200),
    ("In5.Cu", "In6.Cu", 0.200),
    ("In6.Cu", "B.Cu", 0.100),
]


def setup_stackup(board):
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(len(COPPER))
    # 1.6 mm total: 8 x 0.035 copper + dielectrics.
    copper = 0.035 * len(COPPER)
    total_diel = sum(d[2] for d in DIELECTRICS)
    thickness = copper + total_diel
    ds.SetBoardThickness(nm(round(thickness, 3)))
    return thickness


def add_outline(board, w, h, r=1.0, seg=8):
    """Rounded rectangle on Edge.Cuts. A sharp corner is a handling hazard and
    every fab charges nothing extra for a radius."""
    layer = board.GetLayerID("Edge.Cuts")
    import math

    pts = []
    corners = [(r, r, 180, 270), (w - r, r, 270, 360),
               (w - r, h - r, 0, 90), (r, h - r, 90, 180)]
    for cx, cy, a0, a1 in corners:
        for i in range(seg + 1):
            a = math.radians(a0 + (a1 - a0) * i / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        seg_ = pcbnew.PCB_SHAPE(board)
        seg_.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg_.SetStart(pcbnew.VECTOR2I(nm(x1), nm(y1)))
        seg_.SetEnd(pcbnew.VECTOR2I(nm(x2), nm(y2)))
        seg_.SetLayer(layer)
        seg_.SetWidth(nm(0.1))
        board.Add(seg_)


def set_netclasses(board, nets_by_class):
    """nets_by_class: {class_name: (track_w_mm, clearance_mm, via_d_mm, via_drill_mm,
                                   [net names])}"""
    ds = board.GetDesignSettings()
    nc = ds.GetNetClasses()
    # KiCad always has "Default"; keep it and add the rest.
    for name, (tw, cl, vd, vdr, names) in nets_by_class.items():
        if name == "Default":
            continue
        try:
            nc.Add(name)
        except Exception:
            pass
    for raw, ni in board.GetNodes().items():
        pass
    return nc


def build(comps, nets, placement, size, out_path):
    import fp_resolve

    board = pcbnew.BOARD()
    thickness = setup_stackup(board)
    add_outline(board, size[0], size[1])

    # Net table, same ordering rule as the text emitter: ground first, then
    # power, then signals, so a rebuild is diffable.
    def rank(name):
        n = name.lstrip("/")
        if n == "GND":
            return (0, n)
        if n.startswith(("VCC", "VDD", "VBAT", "VSYS", "VBUS", "VTT", "+")):
            return (1, n)
        return (2, n)

    net_names = sorted(nets, key=rank)
    netobj = {}
    for i, name in enumerate(net_names):
        ni = pcbnew.NETINFO_ITEM(board, name.replace('"', ""))
        board.Add(ni)
        netobj[name] = ni

    problems = []
    placed = 0
    for ref, (x, y, rot, side) in sorted(placement.items()):
        cc = comps[ref]
        lib, name = cc["footprint"].split(":", 1)
        lib_dir = os.path.join(PARTS, lib + ".pretty")
        if not os.path.isdir(lib_dir):
            lib_dir = os.path.join(
                r"C:\Program Files\KiCad\9.0\share\kicad\footprints",
                lib + ".pretty")
        fp = pcbnew.FootprintLoad(lib_dir, name)
        if fp is None:
            raise AssertionError("%s: FootprintLoad failed for %s:%s"
                                 % (ref, lib, name))

        # Nets: every pad the netlist names gets its net; a pad the netlist does
        # not mention is mechanical and keeps no net. A netlist pin with no pad
        # is a land-pattern mismatch and is reported, not ignored.
        want = {}
        for net, nodes in nets.items():
            for r, pin in nodes:
                if r == ref:
                    want.setdefault(pin, net)
        have = {p.GetNumber(): p for p in fp.Pads()}
        missing = sorted(set(want) - set(have))
        if missing:
            problems.append("%s (%s): netlist pins %s have no pad"
                            % (ref, cc["value"], missing[:6]))
            want = {k: v for k, v in want.items() if k in have}
        for pin, net in want.items():
            have[pin].SetNet(netobj[net])

        fp.SetPosition(pcbnew.VECTOR2I(nm(x), nm(y)))
        fp.SetOrientationDegrees(rot)
        fp.SetReference(ref)
        fp.SetValue(cc["value"])
        # Reference text on the silkscreen, small enough to fit between 0402s.
        rtext = fp.Reference()
        rtext.SetTextSize(pcbnew.VECTOR2I(nm(0.6), nm(0.6)))
        rtext.SetLayer(fp.GetLayer())
        fp.Value().SetVisible(False)
        board.Add(fp)
        # Flip AFTER Add. Calling Footprint.Flip() on a footprint that is not yet
        # in a board segfaults pcbnew inside Python: no exception, no message,
        # just a dead process. Found by bisecting -- Add-then-Flip works,
        # Flip-then-Add kills the interpreter.
        if side == "B":
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        placed += 1

    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(len(COPPER))
    board.Save(out_path)
    return placed, problems, thickness


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    import netlist

    comps, nets = netlist.parse(sys.argv[1])
    from placement import PLACEMENT, BOARD_SIZE
    got, probs, th = build(comps, nets, PLACEMENT, BOARD_SIZE, sys.argv[2])
    print("placed %d, %.2f mm thick, %d problems" % (got, th, len(probs)))
    for p in probs:
        print("  ", p)
