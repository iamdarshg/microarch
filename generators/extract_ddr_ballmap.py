"""Extract the MT41K512M16 x16 96-ball FBGA ball map from Micron's datasheet.

Figure 2 (page 6) is a vector grid with the ball names placed as text, so the
job is to locate the row labels (A..V) and column labels (1..9) to build the
lattice, then assign each signal text item to its nearest lattice cell.

This matters because easyeda2kicad returned a *zero-pin* symbol for the part:
without this map there is no DDR symbol at all.
"""
import json
import os
import re
import sys

import pymupdf

PDF = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "research", "memory", "MT41K512M16VRP.pdf")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "research", "memory", "ddr_ballmap.json")

ROWS = "ABCDEFGHJKLMNPRT"
COLS = "123459678"  # placeholder; real order fixed below


def main():
    doc = pymupdf.open(PDF)
    page = doc[5]  # page 6, 1-based
    words = page.get_text("words")  # x0,y0,x1,y1,text,block,line,wordno

    # A ball name is a non-trivial token; grid labels are single chars.
    row_lbl = {}
    col_lbl = {}
    for x0, y0, x1, y1, txt, *_ in words:
        t = txt.strip()
        if len(t) == 1 and t in ROWS:
            row_lbl[t] = (x0 + x1) / 2
        elif len(t) == 1 and t.isdigit():
            col_lbl[t] = (x0 + x1) / 2

    print("row labels found:", "".join(sorted(row_lbl, key=lambda r: ROWS.index(r))))
    print("col labels found:", "".join(sorted(col_lbl, key=lambda c: int(c))))

    # Row labels sit in a vertical strip left of the grid; column labels above it.
    # Their coordinate IS the lattice coordinate, so we can match by value.
    rowx = sorted(row_lbl.values())
    coly = sorted(col_lbl.values())
    # drop duplicated coincident detections (a label may also appear elsewhere)
    def uniq(v, tol=6.0):
        out = []
        for x in v:
            if not out or abs(x - out[-1]) > tol:
                out.append(x)
        return out
    rowx, coly = uniq(rowx), uniq(coly)
    print("distinct row x:", len(rowx), "distinct col y:", len(coly))

    # The grid is drawn with lines; use them for exact cell centres.
    xs, ys = set(), set()
    for d in page.get_drawings():
        for it in d["items"]:
            if it[0] == "l":
                p, q = it[1], it[2]
                if abs(p.x - q.x) < 0.3:
                    xs.add(round(p.x, 2))
                if abs(p.y - q.y) < 0.3:
                    ys.add(round(p.y, 2))
            elif it[0] == "re":
                r = it[1]
                xs.update({round(r.x0, 2), round(r.x1, 2)})
                ys.update({round(r.y0, 2), round(r.y1, 2)})
    xs, ys = sorted(xs), sorted(ys)
    print("grid vertical lines:", len(xs), "horizontal lines:", len(ys))

    # Ball names: everything that is not a label and looks like a signal.
    cells = []
    for x0, y0, x1, y1, txt, *_ in words:
        t = txt.strip()
        if not t:
            continue
        if len(t) == 1 and (t in ROWS or t.isdigit()):
            continue
        if t in ("Notes:", "1.", "2.", "Example", "D7", "NF", "=", "A", "B"):
            continue
        if re.fullmatch(r"[A-Za-z0-9#/_]+", t):
            cells.append(((x0 + x1) / 2, (y0 + y1) / 2, t))

    print("candidate ball labels:", len(cells))
    json.dump({"rowx": rowx, "coly": coly, "xs": xs[:80], "ys": ys[:80],
               "cells": [[round(a, 2), round(b, 2), c] for a, b, c in cells]},
              open(OUT, "w"), indent=1)
    print("wrote", OUT)
    for a, b, c in cells[:20]:
        print(f"  {c:8s} @ ({a:7.1f}, {b:7.1f})")


if __name__ == "__main__":
    main()