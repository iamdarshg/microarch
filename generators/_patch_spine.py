r"""Fix the spine-label collision: track wire nets in the emitter and place
spine labels in free space.

THE BUG (measured, not guessed)
------------------------------
On sheet 02 the DRAM `U201` has 18 `VCC_DDR` pins on its LEFT edge and 2 `GND`
pins on the same LEFT edge (A9 at y=130.81, B3 at y=133.35). `spine()` drew:

    VCC spine  x = 237.49 - 6.35 = 231.14, taps y = 85.09 .. 128.27
    GND spine  x = 237.49 - 8.89 = 228.60, taps y = 130.81, 133.35
    GND stubs  from (237.49, 130.81) to (228.60, 130.81)   <- runs right
                                                            through x=231.14

and then extended the VCC spine's tail one 2.54 step past its last tap, to
y=130.81 -- which is exactly the GND stub row. The label `VCC_DDR` anchored at
(231.14, 130.81) therefore sat ON the GND stub wire, and KiCad joined the nets:
the netlist showed `VCC_DDR` with 99 nodes including every GND ball, and no
`GND` net at all.

THE FIX
-------
1. `Sch.wire()/.label()/.global_label()/power comp()` now record their net, and
   `Sch.check_foreign()` proves that no two elements of DIFFERENT nets share a
   point. Two nets touching is a short, always, so this is a valid invariant for
   every sheet -- not just this one.
2. `spine()` no longer grows a tail along the spine axis (which is the only
   direction that can run into another net's stub row). It puts the label on a
   short tail pointing AWAY FROM THE BODY, at the group's first or last tap,
   whichever end is clear, and asserts that one of them is.

Run: python -X utf8 generators\_patch_spine.py
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- kicad_sch.py
K_PATH = os.path.join(HERE, "kicad_sch.py")
src = io.open(K_PATH, encoding="utf-8").read()

OLD_INIT = "        self.root_uuid = root_uuid\n        self._pages: dict[str, str] = {}\n"
NEW_INIT = (
    "        self.root_uuid = root_uuid\n"
    "        self._pages: dict[str, str] = {}\n"
    "        # (x1, y1, x2, y2, net) for every drawn element, so that\n"
    '        # check_foreign() can prove two nets never touch (see _patch_spine.py)\n'
    "        self._segs: list[tuple[float, float, float, float, str | None]] = []\n"
)
assert src.count(OLD_INIT) == 1, "init anchor not unique"
src = src.replace(OLD_INIT, NEW_INIT)

# --- replace wire() with a net-recording version + add the invariant checks ---
i = src.index("    def wire(self, x1, y1, x2, y2):")
j = src.index("    def bus(self, x1, y1, x2, y2):", i)

NEW_WIRE = '''    def record(self, x1, y1, x2, y2, net):
        """Remember a drawn element so check_foreign() can inspect it."""
        if net is not None:
            self._segs.append((round(x1, 4), round(y1, 4),
                               round(x2, 4), round(y2, 4), net))

    def check_foreign(self, tol=1e-6):
        """Every pair of DIFFERENT-net elements that share a point.

        Two nets touching anywhere is a short circuit, so this is a valid gate
        for every sheet. Returned as (net_a, net_b, x, y) tuples.
        """
        bad = []
        n = len(self._segs)
        for a in range(n):
            ax1, ay1, ax2, ay2, na = self._segs[a]
            for b in range(a + 1, n):
                bx1, by1, bx2, by2, nb = self._segs[b]
                if na == nb:
                    continue
                if seg_intersect((ax1, ay1, ax2, ay2), (bx1, by1, bx2, by2)):
                    bad.append((na, nb, ax1, ay1))
        return bad

    def assert_no_foreign(self, where=""):
        bad = self.check_foreign()
        if bad:
            lines = ["%s: %d net-to-net shorts" % (where or "sheet", len(bad))]
            seen = set()
            for na, nb, x, y in bad:
                key = (na, nb)
                if key in seen:
                    continue
                seen.add(key)
                lines.append("  %s touches %s near (%s, %s)" % (na, nb, x, y))
            raise AssertionError("\\n".join(lines))
        return len(self._segs)

    def wire(self, x1, y1, x2, y2, net=None):
        assert (snap(x1), snap(y1)) == (round(x1, 4), round(y1, 4)), \\
            f"wire endpoint off grid: {(x1, y1)}"
        self.record(x1, y1, x2, y2, net)
        self.parts.append(
            f"\\t(wire\\n\\t\\t(pts\\n\\t\\t\\t(xy {fmt(x1)} {fmt(y1)}) (xy {fmt(x2)} {fmt(y2)})\\n\\t\\t)\\n"
            f"\\t\\t(stroke\\n\\t\\t\\t(width 0)\\n\\t\\t\\t(type default)\\n\\t\\t)\\n"
            f'\\t\\t(uuid "{uid(self._seed("wire"))}")\\n\\t)')

'''
src = src[:i] + NEW_WIRE + src[j:]

# --- module-level segment intersection (axis aligned, exact on the 1.27 grid)
SEG_FN = '''def _on_seg(sx1, sy1, sx2, sy2, px, py, tol=1e-6):
    """Is (px, py) on the axis-aligned segment? Handles zero-length points."""
    if abs(sx1 - sx2) < tol and abs(sy1 - sy2) < tol:
        return abs(px - sx1) < tol and abs(py - sy1) < tol
    if abs(sx1 - sx2) < tol:
        return abs(px - sx1) < tol and \\
            min(sy1, sy2) - tol <= py <= max(sy1, sy2) + tol
    if abs(sy1 - sy2) < tol:
        return abs(py - sy1) < tol and \\
            min(sx1, sx2) - tol <= px <= max(sx1, sx2) + tol
    return False


def seg_intersect(a, b, tol=1e-6):
    """Do two axis-aligned segments share any point (endpoints included)?"""
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    if _on_seg(ax1, ay1, ax2, ay2, bx1, by1, tol) or \\
       _on_seg(ax1, ay1, ax2, ay2, bx2, by2, tol) or \\
       _on_seg(bx1, by1, bx2, by2, ax1, ay1, tol) or \\
       _on_seg(bx1, by1, bx2, by2, ax2, ay2, tol):
        return True
    # a crossing needs one vertical and one horizontal
    a_v = abs(ax1 - ax2) < tol
    b_v = abs(bx1 - bx2) < tol
    if a_v and not b_v:
        return min(bx1, bx2) - tol <= ax1 <= max(bx1, bx2) + tol and \\
            min(ay1, ay2) - tol <= by1 <= max(ay1, ay2) + tol
    if b_v and not a_v:
        return min(ax1, ax2) - tol <= bx1 <= max(ax1, ax2) + tol and \\
            min(by1, by2) - tol <= ay1 <= max(by1, by2) + tol
    return False


'''
anchor = "def uid("
assert src.count(anchor) == 1
src = src.replace(anchor, SEG_FN + anchor)

# --- record anchors too: a label sitting on another net's wire is a short ---
# --- power symbols are anchors too: a GND symbol on another net's wire shorts ---
OLD_PWR = '''        name = net.split(":", 1)[1] if net.startswith("power:") else net
        self.comp("power:" + name, f"#PWR{self._next_pwr():03d}", name, x, y,
                  rot, mirror, hide_value=False)'''
NEW_PWR = '''        name = net.split(":", 1)[1] if net.startswith("power:") else net
        self.record(x, y, x, y, name)
        self.comp("power:" + name, f"#PWR{self._next_pwr():03d}", name, x, y,
                  rot, mirror, hide_value=False)'''
assert src.count(OLD_PWR) == 1, "pwr anchor not unique"
src = src.replace(OLD_PWR, NEW_PWR)

OLD_LBL = '''    def label(self, name, x, y, rot=0, size=FONT, justify="left bottom"):
        self.parts.append('''
NEW_LBL = '''    def label(self, name, x, y, rot=0, size=FONT, justify="left bottom"):
        self.record(x, y, x, y, name)
        self.parts.append('''
assert src.count(OLD_LBL) == 1
src = src.replace(OLD_LBL, NEW_LBL)

OLD_GLBL = '''    def global_label(self, name, x, y, rot=0, shape="bidirectional", size=FONT,
                     justify="left"):
        self.parts.append('''
NEW_GLBL = '''    def global_label(self, name, x, y, rot=0, shape="bidirectional", size=FONT,
                     justify="left"):
        self.record(x, y, x, y, name)
        self.parts.append('''
assert src.count(OLD_GLBL) == 1
src = src.replace(OLD_GLBL, NEW_GLBL)

io.open(K_PATH, "w", encoding="utf-8").write(src)
print("kicad_sch.py patched")

# ------------------------------------------------------------------ ic_sheet.py
IC_PATH = os.path.join(HERE, "ic_sheet.py")
src = io.open(IC_PATH, encoding="utf-8").read()

i = src.index("    def spine(self, numbers, net, dist=6.35, size=K.FONT, gnd_at_end=None):")
j = src.index("    def wire(self, netmap, nc=(), gnd_sym=\"power:GND\", skip=()):", i)

NEW_SPINE = '''    def spine(self, numbers, net, dist=6.35, size=K.FONT, gnd_at_end=None,
              tag=None):
        """Tie a GROUP of same-net pins to one bus and label it once.

        This is how a human draws a BGA power bank: twenty `VCC_DDR` pins do not
        get twenty rail labels, they get short stubs onto a spine with one label
        at the end. It is also the only readable way to handle 26 VSS balls.

        Two rules make it safe, and both were learned from a real short:

        * The spine is a CHAIN of segments with a junction at every tap, never
          one long wire with taps in its middle -- KiCad does not connect a
          junction that lies inside a wire.
        * The label tail points AWAY FROM THE BODY, never along the spine axis.
          Growing the tail along the spine runs it into the stub row of the next
          group on the same edge: on sheet 02 the `VCC_DDR` tail reached
          y=130.81, which is the row of the `GND` ball A9, and shorted the whole
          DDR rail to ground.
        """
        tag = tag or (gnd_at_end or net)
        groups = {}
        for n in numbers:
            px, py = self.at(n)
            dx, dy = self.outward(n)
            groups.setdefault((dx, dy), []).append((snap(px), snap(py)))

        out = []
        for (dx, dy), pts in sorted(groups.items()):
            if dx:                                  # pins on a vertical side
                pts.sort(key=lambda p: p[1])
                sx = snap(pts[0][0] + dx * dist)
                taps = [p[1] for p in pts]
                assert len(set(taps)) == len(taps), \\
                    f"{self.ref}: two pins on the same row, spine would overlap"
                for (px, py), y in zip(pts, taps):
                    self.S.wire(px, py, sx, y, net=tag)
                    self.S.junction(sx, y)
                for a, b in zip(taps, taps[1:]):
                    self.S.wire(sx, a, sx, b, net=tag)
                # label on a short tail pointing away from the body
                ex = snap(sx + dx * 2.54)
                end = None
                for ty in (taps[-1], taps[0]):
                    if not self._foreign(sx, ty, ex, ty, tag):
                        end = ty
                        break
                assert end is not None, (
                    f"{self.ref}: no clear end for spine {tag} at x={sx}; "
                    f"taps {taps[0]}..{taps[-1]}")
                self.S.wire(sx, end, ex, end, net=tag)
                if gnd_at_end:
                    self.S.pwr(gnd_at_end, ex, end, rot=0)
                else:
                    self.S.global_label(net, ex, end,
                                        rot=0 if dx > 0 else 180,
                                        shape="input",
                                        justify="left" if dx > 0 else "right",
                                        size=size)
            else:                                   # pins on a horizontal edge
                pts.sort(key=lambda p: p[0])
                sy = snap(pts[0][1] + dy * dist)
                taps = [p[0] for p in pts]
                assert len(set(taps)) == len(taps), \\
                    f"{self.ref}: two pins on the same column"
                for (px, py), x in zip(pts, taps):
                    self.S.wire(px, py, x, sy, net=tag)
                    self.S.junction(x, sy)
                for a, b in zip(taps, taps[1:]):
                    self.S.wire(a, sy, b, sy, net=tag)
                ey = snap(sy + dy * 2.54)
                end = None
                for tx in (taps[-1], taps[0]):
                    if not self._foreign(tx, sy, tx, ey, tag):
                        end = tx
                        break
                assert end is not None, (
                    f"{self.ref}: no clear end for spine {tag} at y={sy}")
                self.S.wire(end, sy, end, ey, net=tag)
                if gnd_at_end:
                    self.S.pwr(gnd_at_end, end, ey, rot=0)
                else:
                    self.S.global_label(net, end, ey,
                                        rot=90 if dy < 0 else 270,
                                        shape="input", justify="left",
                                        size=size)
            out.append((dx, dy, len(pts)))
        return out

    def _foreign(self, x1, y1, x2, y2, tag):
        """Would this segment touch an element of a different net?"""
        for ax1, ay1, ax2, ay2, na in self.S._segs:
            if na == tag:
                continue
            if K.seg_intersect((x1, y1, x2, y2), (ax1, ay1, ax2, ay2)):
                return True
        return False

'''
src = src[:i] + NEW_SPINE + src[j:]

# Part.label draws the pin stub: tag it so the invariant can see it.
OLD_PL = '''        ex, ey = snap(px + dx * stub), snap(py + dy * stub)
        if (ex, ey) != (snap(px), snap(py)):
            self.S.wire(px, py, ex, ey)'''
NEW_PL = '''        ex, ey = snap(px + dx * stub), snap(py + dy * stub)
        if (ex, ey) != (snap(px), snap(py)):
            self.S.wire(px, py, ex, ey, net=net)'''
assert src.count(OLD_PL) == 1, "Part.label stub anchor not unique"
src = src.replace(OLD_PL, NEW_PL)

io.open(IC_PATH, "w", encoding="utf-8").write(src)
print("ic_sheet.py patched")
