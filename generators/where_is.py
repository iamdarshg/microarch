"""Where the big parts actually sit, and what each footprint's pad box is.

The freerouting log reported an eMMC via-in-pad colliding with a DDR ball
(`FixedVia#4419 [net EMMC_CLK] <-> U201.M7`). Either the two packages overlap, or
the via-in-pad generator put a via somewhere other than the pad it belongs to.
This prints, for the parts named on the command line, the placement position, the
pad-count, and the pad bounding box, plus the distance between each pair -- so the
answer comes from the file instead of from two models disagreeing silently.
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PAD = re.compile(r"\(pad\s+\"?([^\s\")]+)\"?\s+\w+\s+(?:\w+\s+)?"
                 r"\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)\s*"
                 r"\(size\s+([-\d.]+)\s+([-\d.]+)\)")


def main(argv):
    pcb = argv[0] if argv else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    want = argv[1:] or ["U1", "U201", "U202", "U501", "U601", "U701"]
    with io.open(pcb, encoding="utf-8", errors="replace") as fh:
        text = fh.read()

    head = re.compile(r'\(footprint\s+"([^"]+)"\s+\(layer\s+"([^"]+)"\)'
                      r'(?:(?!\(footprint).)*?\(at\s+([-\d.]+)\s+([-\d.]+)'
                      r'(?:\s+([-\d.]+))?\)', re.S)
    found = {}
    starts = [(m.start(), m) for m in head.finditer(text)]
    for idx, (pos, m) in enumerate(starts):
        end = starts[idx + 1][0] if idx + 1 < len(starts) else len(text)
        block = text[pos:end]
        ref = re.search(r'\(fp_text reference "([^"]+)"', block)
        if not ref:
            ref = re.search(r'\(property "Reference" "([^"]+)"', block)
        ref = ref.group(1) if ref else "?"
        if ref not in want:
            continue
        pads = PAD.findall(block)
        if not pads:
            print("%-6s %-24s NO PADS" % (ref, m.group(1)))
            continue
        xs = [float(p[1]) for p in pads]
        ys = [float(p[2]) for p in pads]
        ws = [float(p[4]) for p in pads]
        hs = [float(p[5]) for p in pads]
        found[ref] = dict(lib=m.group(1), layer=m.group(2),
                          x=float(m.group(3)), y=float(m.group(4)),
                          rot=float(m.group(5) or 0), n=len(pads),
                          box=(min(xs) - max(ws) / 2, min(ys) - max(hs) / 2,
                               max(xs) + max(ws) / 2, max(ys) + max(hs) / 2))
        f = found[ref]
        print("%-6s %-26s %-6s at (%7.2f,%7.2f) rot %3.0f  %3d pads  "
              "pad box %.2f..%.2f x %.2f..%.2f"
              % (ref, f["lib"][:26], f["layer"], f["x"], f["y"], f["rot"],
                 f["n"], f["box"][0], f["box"][2], f["box"][1], f["box"][3]))

    refs = [r for r in want if r in found]
    print()
    for i in range(len(refs)):
        for j in range(i + 1, len(refs)):
            a, b = found[refs[i]], found[refs[j]]
            dx = abs(a["x"] - b["x"])
            dy = abs(a["y"] - b["y"])
            # separation of the pad boxes, not the origins
            gx = max(a["box"][0], b["box"][0]) - min(a["box"][2], b["box"][2])
            gy = max(a["box"][1], b["box"][1]) - min(a["box"][3], b["box"][3])
            flag = ""
            if gx < 0 and gy < 0:
                flag = "  <-- PAD BOXES OVERLAP"
            print("%s vs %s: centres %.2f / %.2f mm apart, box gap %.2f / %.2f%s"
                  % (refs[i], refs[j], dx, dy, gx, gy, flag))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))