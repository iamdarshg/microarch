"""Find parts whose pad copper actually overlaps another part's pads.

WHY THIS EXISTS

freerouting reported `FixedVia#4419 [net EMMC_CLK] <-> U201.M7 [net DDR3_A15]`
-- an eMMC via-in-pad colliding with a DDR ball. That can only happen if `U501`
(eMMC) and `U201` (DRAM) physically overlap on the board. The placement packer
claims 0 problems, but it works in courtyard boxes; the DRC works in copper.
This reads the board text and checks every footprit's pad rectangles against
every other footprint's, on the same side, so the two models cannot disagree.

Coordinates and sizes are mm in the file's own units; no pcbnew load (which takes
minutes on this board and has hung before).
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def parse(pcb):
    with io.open(pcb, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    fps = []
    # `(footprint "NAME" (layer "F.Cu") (uuid ...) (at X Y [R]) ...)` -- the
    # uuid sits between the layer and the position, so the match has to allow
    # arbitrary tokens there. Requiring `(layer ...)(at ...)` adjacent parsed
    # ZERO footprints and the overlap check then reported a clean board with
    # total confidence, which is the worst possible failure mode for a checker.
    head = re.compile(r'\(footprint\s+"([^"]+)"\s+\(layer\s+"([^"]+)"\)'
                      r'(?:(?!\(footprint).)*?\(at\s+([-\d.]+)\s+([-\d.]+)'
                      r'(?:\s+([-\d.]+))?\)', re.S)
    for m in head.finditer(text):
        lib, layer = m.group(1), m.group(2)
        x, y, rot = float(m.group(3)), float(m.group(4)), float(m.group(5) or 0)
        # capture the block up to the matching close
        start = m.end()
        depth = 1
        i = start
        while i < len(text) and depth:
            if text[i] == "(":
                depth += 1
            elif text[i] == ")":
                depth -= 1
            i += 1
        block = text[start:i]
        ref = re.search(r'\(fp_text reference "([^"]+)"', block) or \
            re.search(r'\(property "Reference" "([^"]+)"', block)
        ref = ref.group(1) if ref else "?"
        pads = []
        for pm in re.finditer(r"\(pad\s+\"?([^\s\")]+)\"?\s+\w+\s+(?:\w+\s+)?"
                              r"\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)\s*"
                              r"\(size\s+([-\d.]+)\s+([-\d.]+)\)", block):
            pads.append((pm.group(1), float(pm.group(2)), float(pm.group(3)),
                         float(pm.group(5)), float(pm.group(6))))
        fps.append(dict(lib=lib, layer=layer, x=x, y=y, rot=rot, ref=ref,
                        pads=pads))
    return fps


def abs_pads(fp):
    """Pad rectangles in board coordinates (ignores rotation: 0/90 are enough)."""
    out = []
    for num, px, py, w, h in fp["pads"]:
        ax, ay = px, py
        if abs(fp["rot"] - 90) < 1:
            ax, ay = -py, px
        elif abs(fp["rot"] - 180) < 1:
            ax, ay = -px, -py
        elif abs(fp["rot"] - 270) < 1:
            ax, ay = py, -px
        cx, cy = fp["x"] + ax, fp["y"] + ay
        rw, rh = (h, w) if abs(fp["rot"] % 180 - 90) < 1 else (w, h)
        out.append((num, cx - rw / 2, cy - rh / 2, cx + rw / 2, cy + rh / 2))
    return out


def overlap(a, b):
    return (a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4])


def main(argv):
    pcb = argv[0] if argv else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    fps = parse(pcb)
    print("%d footprints parsed" % len(fps))
    by = {}
    for fp in fps:
        by.setdefault(fp["ref"], fp)
    # coarse filter: bounding box of all pads
    boxes = []
    for fp in fps:
        pads = abs_pads(fp)
        if not pads:
            continue
        x0 = min(p[1] for p in pads)
        y0 = min(p[2] for p in pads)
        x1 = max(p[3] for p in pads)
        y1 = max(p[4] for p in pads)
        boxes.append((fp, pads, (x0, y0, x1, y1)))

    bad = []
    n = len(boxes)
    for i in range(n):
        fpi, pi, bi = boxes[i]
        for j in range(i + 1, n):
            fpj, pj, bj = boxes[j]
            if fpi["layer"] != fpj["layer"]:
                continue
            if not overlap((None,) + bi, (None,) + bj):
                continue
            hits = []
            for pa in pi:
                for pb in pj:
                    if overlap(pa, pb):
                        hits.append((pa[0], pb[0]))
                        break
                if hits:
                    break
            if hits:
                bad.append((fpi["ref"], fpj["ref"], fpi["layer"], hits[0]))
    print("\noverlapping footprint pairs on the same side: %d" % len(bad))
    for a, b, layer, hit in bad:
        print("  %-8s <-> %-8s on %-6s  first pad clash %s/%s"
              % (a, b, layer, hit[0], hit[1]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))