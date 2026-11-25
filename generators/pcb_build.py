"""Build the board file: outline, stackup, netclasses, and every footprint placed.

WHY A GENERATOR AND NOT A GUI

An 8-layer, 289-part board with a 478-ball BGA at mixed 0.5/0.65 mm pitch is not
something to hand-place in a GUI session: the placement has to be *reasoned*
(processor and DDR closest together, PMIC near its loads, radios at the edges,
USB/display/camera on the edges their enclosure needs) and it has to be
*reproducible* so a reviewer can diff it. So placement is data, in `placement.py`,
and this module turns data plus the vendored land patterns into a .kicad_pcb.

FORMAT NOTES THAT COST TIME

* A footprint instance in a .kicad_pcb is a `(footprint "lib:name" ...)` block
  whose pads are inlined. A `.kicad_mod` file's body is exactly that content, so
  copying the body and re-emitting the header is the honest way to place a part
  without a GUI round-trip.
* Pad `(net N "name")` must reference a net declared in the board's `(net ...)`
  table, and the numbers must agree. Emitting pads with net NAMES and then
  patching the numbers is how you get a board whose ratsnest and netlist disagree.
* The `(layer ...)` on a footprint instance is where the part sits: F.Cu for the
  top, B.Cu for the bottom. A back-side part needs `(layer "B.Cu")` AND its pads
  mirrored, which the `.kicad_mod` body does not do for you.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PARTS = os.path.join(ROOT, "kicad", "parts")
SYS = r"C:\Program Files\KiCad\9.0\share\kicad\footprints"

LAYERS = [
    ("F.Cu", "signal"),
    ("In1.Cu", "signal"),
    ("In2.Cu", "power"),
    ("In3.Cu", "signal"),
    ("In4.Cu", "signal"),
    ("In5.Cu", "power"),
    ("In6.Cu", "signal"),
    ("B.Cu", "signal"),
]


def find_fp(lib, name):
    vend = os.path.join(PARTS, lib + ".pretty", name + ".kicad_mod")
    if os.path.exists(vend):
        return vend
    sysp = os.path.join(SYS, lib + ".pretty", name + ".kicad_mod")
    if os.path.exists(sysp):
        return sysp
    import glob
    hits = glob.glob(os.path.join(PARTS, "*.pretty", name + ".kicad_mod"))
    return hits[0] if hits else None


def fp_body(path):
    """The inner content of a .kicad_mod (everything between its outer parens)."""
    with open(path, encoding="utf-8") as fh:
        t = fh.read()
    i = t.find("(")
    depth = 0
    j = i
    while j < len(t):
        ch = t[j]
        if ch == '"':
            j += 1
            while j < len(t) and t[j] != '"':
                if t[j] == "\\":
                    j += 1
                j += 1
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return t[i + 1:j]
        j += 1
    raise AssertionError("unbalanced footprint: %s" % path)


def pad_numbers(body):
    return re.findall(r'\(pad\s+"?([^\s")]+)"?\s+\w+\s+\w+', body)


def strip_pad_nets(body):
    """Remove any `(net ...)` inside pads so the caller can set them."""
    return re.sub(r"\s*\(net \d+ \"[^\"]*\"\)", "", body)


def fmt(v):
    if abs(v - round(v)) < 1e-9:
        return "%d" % round(v)
    return ("%.6f" % v).rstrip("0").rstrip(".")


# KiCad's default netclass is enough for placement; the real classes are
# declared in the .kicad_pro and referenced by name from the board.
def write_board(path, comps, nets, placement, size, title="small-board"):
    """placement: {ref: (x, y, rot, side)} with side 'F' or 'B'."""
    # Net numbers: power/ground first (they get the widest classes), then the
    # rest alphabetically so the numbering is stable across rebuilds.
    def rank(name):
        n = name.lstrip("/")
        if n in ("GND",):
            return (0, n)
        if n.startswith(("VCC", "VDD", "VBAT", "VSYS", "VBUS", "VTT", "+")):
            return (1, n)
        return (2, n)

    net_names = sorted(nets, key=rank)
    net_num = {n: i + 1 for i, n in enumerate(net_names)}

    out = []
    out.append('(kicad_pcb (version 20241229) (generator "small-board-gen")')
    out.append("  (general")
    out.append('    (thickness 1.6)')
    out.append("  )")
    out.append('  (paper "A3")')
    out.append('  (title_block')
    out.append('    (title "%s")' % title)
    out.append('    (rev "A")')
    out.append("  )")

    # ---------------------------------------------------------------- layers
    out.append("  (layers")
    out.append('    (0 "F.Cu" signal)')
    for i, (name, kind) in enumerate(LAYERS[1:-1], start=1):
        out.append('    (%d "%s" %s)' % (i, name, kind))
    out.append('    (%d "B.Cu" signal)' % (len(LAYERS) - 1))
    for name, kind in (
            ("F.Adhes", "user"), ("B.Adhes", "user"),
            ("F.Paste", "user"), ("B.Paste", "user"),
            ("F.SilkS", "user"), ("B.SilkS", "user"),
            ("F.Mask", "user"), ("B.Mask", "user"),
            ("Dwgs.User", "user"), ("Cmts.User", "user"),
            ("Eco1.User", "user"), ("Eco2.User", "user"),
            ("Edge.Cuts", "user"), ("Margin", "user"),
            ("F.CrtYd", "user"), ("B.CrtYd", "user"),
            ("F.Fab", "user"), ("B.Fab", "user")):
        out.append('    "%s" %s' % (name, kind))
    out.append("  )")

    # --------------------------------------------------------------- stackup
    # 8 layers, 1.6 mm, JLC04161H-3313-class: 0.1 mm prepreg to the outer
    # layers so a 0.5 mm-pitch BGA escapes at 4/4 mil, and two inner planes.
    out.append("  (setup")
    out.append("    (stackup")
    out.append("      (layer \"F.Silkscreen\" (type \"Top Silk Screen\"))")
    out.append("      (layer \"F.Paste\" (type \"Top Solder Paste\"))")
    out.append("      (layer \"F.Mask\" (type \"Top Solder Mask\") "
               "(thickness 0.01))")
    out.append("      (layer \"F.Cu\" (type \"copper\") (thickness 0.035))")
    out.append("      (layer \"dielectric 1\" (type \"prepreg\") "
               "(thickness 0.1) (material \"FR4\") (epsilon_r 4.2) "
               "(loss_tangent 0.02))")
    out.append("      (layer \"In1.Cu\" (type \"copper\") (thickness 0.035))")
    out.append("      (layer \"dielectric 2\" (type \"core\") "
               "(thickness 0.12) (material \"FR4\") (epsilon_r 4.2) "
               "(loss_tangent 0.02))")
    out.append("      (layer \"In2.Cu\" (type \"copper\") (thickness 0.035))")
    out.append("      (layer \"dielectric 3\" (type \"prepreg\") "
               "(thickness 0.1) (material \"FR4\") (epsilon_r 4.2) "
               "(loss_tangent 0.02))")
    out.append("      (layer \"In3.Cu\" (type \"copper\") (thickness 0.035))")
    out.append("      (layer \"dielectric 4\" (type \"core\") "
               "(thickness 0.12) (material \"FR4\") (epsilon_r 4.2) "
               "(loss_tangent 0.02))")
    out.append("      (layer \"In4.Cu\" (type \"copper\") (thickness 0.035))")
    out.append("      (layer \"dielectric 5\" (type \"prepreg\") "
               "(thickness 0.1) (material \"FR4\") (epsilon_r 4.2) "
               "(loss_tangent 0.02))")
    out.append("      (layer \"In5.Cu\" (type \"copper\") (thickness 0.035))")
    out.append("      (layer \"dielectric 6\" (type \"core\") "
               "(thickness 0.12) (material \"FR4\") (epsilon_r 4.2) "
               "(loss_tangent 0.02))")
    out.append("      (layer \"In6.Cu\" (type \"copper\") (thickness 0.035))")
    out.append("      (layer \"dielectric 7\" (type \"prepreg\") "
               "(thickness 0.1) (material \"FR4\") (epsilon_r 4.2) "
               "(loss_tangent 0.02))")
    out.append("      (layer \"B.Cu\" (type \"copper\") (thickness 0.035))")
    out.append("      (layer \"B.Mask\" (type \"Bottom Solder Mask\") "
               "(thickness 0.01))")
    out.append("      (layer \"B.Paste\" (type \"Bottom Solder Paste\"))")
    out.append("      (layer \"B.Silkscreen\" (type \"Bottom Silk Screen\"))")
    out.append("      (copper_finish \"ENIG\")")
    out.append("      (dielectric_constraints no)")
    out.append("    )")
    out.append("    (pad_to_mask_clearance 0)")
    out.append("    (allow_soldermask_bridges_in_footprints no)")
    out.append("  )")

    # ------------------------------------------------------------------ nets
    for name in net_names:
        out.append('  (net %d "%s")' % (net_num[name], name.replace('"', "")))

    # -------------------------------------------------------------- outline
    w, h = size
    pts = [(0, 0), (w, 0), (w, h), (0, h)]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        out.append('  (gr_line (start %s %s) (end %s %s) '
                   '(stroke (width 0.1) (type solid)) (layer "Edge.Cuts"))'
                   % (fmt(x1), fmt(y1), fmt(x2), fmt(y2)))

    # ------------------------------------------------------------ footprints
    placed = 0
    for ref, (x, y, rot, side) in sorted(placement.items()):
        if ref not in comps:
            raise AssertionError("placement names %s, not in the netlist" % ref)
        cc = comps[ref]
        if ":" not in cc["footprint"]:
            raise AssertionError("%s has no footprint" % ref)
        lib, name = cc["footprint"].split(":", 1)
        p = find_fp(lib, name)
        if not p:
            raise AssertionError("%s: no file for %s" % (ref, cc["footprint"]))
        body = strip_pad_nets(fp_body(p))

        # Attach nets. A pad with no net is a mechanical pad (a shield tab, a
        # mounting hole) and is left alone; a pad whose number is absent from
        # the netlist is reported, because that is a land pattern whose pin
        # names differ from the schematic symbol's.
        want = {}
        for net, nodes in nets.items():
            for r, pin in nodes:
                if r == ref:
                    want.setdefault(pin, net)
        have = set(pad_numbers(body))
        missing = sorted(set(want) - have)
        if missing:
            raise AssertionError(
                "%s (%s): netlist pins %s have no pad in %s"
                % (ref, cc["value"], missing[:8], name))

        def add_net(m):
            num = m.group(1)
            if num in want:
                return '%s (net %d "%s")' % (
                    m.group(0), net_num[want[num]], want[num].replace('"', ""))
            return m.group(0)

        # Insert the net right after each pad's (at ...) so KiCad accepts it.
        def pad_with_net(m):
            blk = m.group(0)
            num = m.group(1)
            if num not in want:
                return blk
            netdecl = ' (net %d "%s")' % (
                net_num[want[num]], want[num].replace('"', ""))
            return re.sub(r'(\(at\s+[-\d.]+\s+[-\d.]+(?:\s+[-\d.]+)?\))',
                          r"\1" + netdecl, blk, count=1)

        body = re.sub(r'\(pad\s+"?([^\s")]+)"?\s+\w+\s+\w+.*?\)\s*\)',
                      pad_with_net, body, flags=re.S)

        layer = "F.Cu" if side == "F" else "B.Cu"
        out.append('  (footprint "%s:%s"' % (lib, name))
        out.append('    (layer "%s")' % layer)
        out.append('    (uuid "%s")' % ("00000000-0000-0000-0000-%012d"
                                        % (placed + 1)))
        out.append('    (at %s %s %s)' % (fmt(x), fmt(y), fmt(rot)))
        out.append('    (property "Reference" "%s"' % ref)
        out.append("      (at 0 0 0)")
        out.append("      (layer \"F.SilkS\")")
        out.append("      (effects (font (size 1 1) (thickness 0.15)))")
        out.append("    )")
        out.append('    (property "Value" "%s"' % cc["value"].replace('"', ""))
        out.append("      (at 0 0 0)")
        out.append("      (layer \"F.Fab\")")
        out.append("      (effects (font (size 1 1) (thickness 0.15)))")
        out.append("    )")
        out.append(body.rstrip())
        out.append("  )")
        placed += 1

    out.append(")")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    return placed
