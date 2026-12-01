"""Map every PWR_FLAG in every sheet to the net it touches.

Needed because the ERC report names the flag (#FLG004) and the sheet where the
VIOLATION appears (/04 Power in ...), which are not the same sheet: the flag can
live anywhere the net reaches. Guessing from the violation sheet found nothing,
because sheet 04 contains no PWR_FLAG at all.

Method: parse each sheet for PWR_FLAG symbols, then find the nearest label or
global label anchor by exact coordinate match, then fall back to "is there a
wire endpoint at the flag position".
"""
import glob
import io
import os
import re

ROOT = r"D:\CodeProjects\small-board\kicad\small-board"

SYM = re.compile(r"\(symbol\s*\(lib_id \"power:PWR_FLAG\"\)(.*?)\n\t\)", re.S)
AT = re.compile(r"\(at ([\d.-]+) ([\d.-]+) ([\d.-]+)\)")
REF = re.compile(r'\(property "Reference" "([^"]+)"')


def parse_sheet(p):
    s = io.open(p, encoding="utf-8").read()
    labels = []
    for pat, kind in ((r'\(global_label "([^"]+)"\s*\(at ([\d.-]+) ([\d.-]+)', "G"),
                      (r'\(label "([^"]+)"\s*\(at ([\d.-]+) ([\d.-]+)', "L")):
        for m in re.finditer(pat, s):
            labels.append((m.group(1), float(m.group(2)), float(m.group(3)), kind))
    wires = []
    for m in re.finditer(r"\(wire \(pts \(xy ([\d.-]+) ([\d.-]+)\) \(xy ([\d.-]+) ([\d.-]+)\)", s):
        wires.append(tuple(float(v) for v in m.groups()))
    flags = []
    for m in SYM.finditer(s):
        body = m.group(1)
        at = AT.search(body)
        ref = REF.search(body)
        if at and ref:
            flags.append((ref.group(1), float(at.group(1)), float(at.group(2))))
    return labels, wires, flags


def main():
    total = 0
    for p in sorted(glob.glob(os.path.join(ROOT, "*.kicad_sch"))):
        labels, wires, flags = parse_sheet(p)
        for ref, x, y in flags:
            total += 1
            near = [(abs(x - lx) + abs(y - ly), nm, k) for nm, lx, ly, k in labels]
            near.sort()
            hit = ""
            if near and near[0][0] <= 12.0:
                hit = "%s (%s) %.2f mm" % (near[0][1], near[0][2], near[0][0])
            w = ""
            for x1, y1, x2, y2 in wires:
                if (abs(x1 - x) < 0.2 and abs(y1 - y) < 0.2) or \
                   (abs(x2 - x) < 0.2 and abs(y2 - y) < 0.2):
                    w = "wire-end"
                    break
            print("%-24s %-8s (%.2f,%.2f)  %-28s %s"
                  % (os.path.basename(p), ref, x, y, hit or "-", w))
    print("total PWR_FLAG symbols: %d" % total)


if __name__ == "__main__":
    main()