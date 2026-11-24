"""One-off: make Sheet.decouple chain its bus into segments.

Why: KiCad does not connect a junction that lies strictly inside a wire.
Evidence gathered from the 87 schematics shipped with KiCad 9:
12287 wire elements, and 0 junctions strictly inside any wire -- junctions
always land on wire endpoints. A single long wire with taps in its middle
therefore silently drops every tap except the two at its ends, which was
exactly the ERC failure on sheet 01 (11 x pin_not_connected + wire_dangling
on the 2nd and 3rd cap of each bank).
"""
import io
import re
import sys

P = r"generators/sch_idioms.py"
t = io.open(P, encoding="utf-8").read()

old = """        x1 = snap(x0 - 5.08)
        x2 = snap(x0 + (len(values) - 1) * pitch)
        self.s.wire(x1, snap(y), x2, snap(y))
        self.s.global_label(rail, x1, snap(y), rot=180, shape="input",
                            justify="right")
        return out"""

new = """        # The bus must be a CHAIN of segments, not one long wire with taps in
        # its middle: KiCad does not connect a junction that sits inside a wire.
        # Evidence: across the 87 demo schematics shipped with KiCad 9 there are
        # 12287 wires and ZERO mid-wire junctions -- junctions always land on
        # wire endpoints. A single long wire silently drops every tap except
        # those at its two ends, which is exactly the ERC failure this fixes.
        yb = snap(y)
        taps = [snap(x0 + i * pitch) for i in range(len(values))]
        x1 = snap(x0 - 5.08)
        pts = [x1] + taps
        for a, b in zip(pts, pts[1:]):
            self.s.wire(a, yb, b, yb)
        self.s.global_label(rail, x1, yb, rot=180, shape="input",
                            justify="right")
        return out"""

if old not in t:
    sys.exit("PATCH TARGET NOT FOUND -- inspect decouple() before retrying")
t = t.replace(old, new)
io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("patched", P)
