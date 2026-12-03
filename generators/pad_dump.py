"""Dump the pad geometry of one footprint, so a land-pattern defect can be
measured instead of guessed. Also reports the annular margin the way KiCad's
rule computes it, which is not the same as min(size) - max(drill) for a slot.

usage: pad_dump.py kicad\\parts\\TYPE-C-31-M-12.pretty\\<file>.kicad_mod
"""
import re
import sys


def blocks(text):
    out = []
    i = 0
    while True:
        j = text.find("(pad ", i)
        if j < 0:
            return out
        d = 0
        k = j
        while k < len(text):
            if text[k] == "(":
                d += 1
            elif text[k] == ")":
                d -= 1
                if d == 0:
                    break
            k += 1
        out.append(text[j:k + 1])
        i = k + 1


def main():
    path = sys.argv[1]
    text = open(path, encoding="utf-8").read()
    print("%-6s %-10s %-9s %-9s %-13s %-13s %s"
          % ("num", "attr", "shape", "size", "drill", "pad box", "annulus"))
    for body in blocks(text):
        m = re.match(r'\(pad\s+"([^"]*)"\s+(\w+)\s+(\w+)', body)
        if not m:
            continue
        num, attr, shape = m.group(1), m.group(2), m.group(3)
        sz = re.search(r"\(size ([-\d.]+) ([-\d.]+)\)", body)
        dr = re.search(r"\(drill (?:oval )?([-\d.]+)(?: ([-\d.]+))?\)", body)
        w, h = (float(sz.group(1)), float(sz.group(2))) if sz else (0, 0)
        dh = dr.group(2) or dr.group(1) if dr else None
        dw = dr.group(1) if dr else None
        if dr:
            # KiCad compares the pad's SHORT side with the drill's LONG side.
            ann = (min(w, h) - max(float(dw), float(dh or dw))) / 2.0
            drill = "%sx%s" % (dw, dh)
        else:
            ann = None
            drill = "-"
        print("%-6s %-10s %-9s %-9s %-13s %-13s %s"
              % (repr(num), attr, shape, "%.2fx%.2f" % (w, h), drill,
                 "%.2fx%.2f" % (w, h),
                 "%.4f" % ann if ann is not None else "-"))


if __name__ == "__main__":
    main()