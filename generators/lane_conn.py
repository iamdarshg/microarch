"""Is each MIPI lane electrically continuous from the SoC ball to the FPC pad?

`lane_drc.py` reports track LENGTH, which cannot distinguish a route from a
fanout stub: a 1.0 mm stub at each end sums to 2.0 mm and looked "routed" while
18.99 mm of the lane was empty copper-free space.  The only honest question is
"does one electrical island contain both end pads", so this builds the island
by zero-gap union-find over pads, tracks and vias (the idiom already recorded
in this project) and answers exactly that.

    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" -u -X utf8 generators\\lane_conn.py
"""
import os
import sys

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MM = 1e6
TOL = 1e-4

BUSES = {
    "DSI": [("DSI_CLKP", "DSI_CLKN"), ("DSI_D0P", "DSI_D0N"),
            ("DSI_D1P", "DSI_D1N"), ("DSI_D2P", "DSI_D2N"),
            ("DSI_D3P", "DSI_D3N")],
    "CSI": [("CSI_CLK0P", "CSI_CLK0N"), ("CSI_D0P", "CSI_D0N"),
            ("CSI_D1P", "CSI_D1N"), ("CSI_D2P", "CSI_D2N"),
            ("CSI_D3P", "CSI_D3N")],
}


class UF:
    def __init__(self):
        self.p = {}

    def find(self, a):
        self.p.setdefault(a, a)
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[ra] = rb


def rect_of(pad):
    bb = pad.GetBoundingBox()
    return (bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM)


def overlaps(a, b, tol=TOL):
    return not (a[2] + tol < b[0] or b[2] + tol < a[0] or
                a[3] + tol < b[1] or b[3] + tol < a[1])


def seg_rect(ax, ay, bx, by, r, tol=TOL):
    # sample the segment; lanes are ~30 mm so 0.05 mm steps cannot miss a pad
    n = max(2, int(max(abs(bx - ax), abs(by - ay)) / 0.05) + 1)
    for k in range(n + 1):
        t = k / (n - 1.0) if n > 1 else 0.0
        x = ax + (bx - ax) * t
        y = ay + (by - ay) * t
        if r[0] - tol <= x <= r[2] + tol and r[1] - tol <= y <= r[3] + tol:
            return True
    return False


def pt_rect(x, y, r, tol=TOL):
    return r[0] - tol <= x <= r[2] + tol and r[1] - tol <= y <= r[3] + tol


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    b = pcbnew.LoadBoard(path)
    names = {c: n.GetNetname() for c, n in b.GetNetsByNetcode().items()}

    # gather per-net copper
    pads, segs, vias = {}, {}, {}
    for fp in b.GetFootprints():
        for p in fp.Pads():
            nm = p.GetNetname()
            if not nm:
                continue
            pads.setdefault(nm, []).append(
                (fp.GetReference(), p.GetNumber(), rect_of(p)))
    for t in b.GetTracks():
        nm = names.get(t.GetNetCode(), "")
        if not nm:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            pos = t.GetPosition()
            ls = list(t.GetLayerSet().Seq())
            w = t.GetWidth(ls[0]) / MM if ls else t.GetDrillValue() * 2 / MM
            vias.setdefault(nm, []).append((pos.x / MM, pos.y / MM, w, set(ls)))
        else:
            s, e = t.GetStart(), t.GetEnd()
            segs.setdefault(nm, []).append(
                (s.x / MM, s.y / MM, e.x / MM, e.y / MM,
                 t.GetWidth() / MM, {t.GetLayer()}))

    def connected(nm):
        """Do the net's two pads share one island?  Returns (ok, n_islands)."""
        uf = UF()
        items = []
        for i, (ref, num, r) in enumerate(pads.get(nm, [])):
            key = ("P", i)
            uf.find(key)
            items.append((key, ("rect", r)))
        for i, (x, y, w, ls) in enumerate(vias.get(nm, [])):
            key = ("V", i)
            uf.find(key)
            items.append((key, ("pt", (x, y, w / 2.0))))
        for i, (ax, ay, bx, by, w, ls) in enumerate(segs.get(nm, [])):
            key = ("T", i)
            uf.find(key)
            items.append((key, ("seg", (ax, ay, bx, by, w / 2.0))))

        def touch(a, b):
            (ka, (ta, va)), (kb, (tb, vb)) = a, b
            if ta == "rect" and tb == "rect":
                return overlaps(va, vb)
            if ta == "rect" and tb == "pt":
                return pt_rect(vb[0], vb[1], va)
            if ta == "pt" and tb == "rect":
                return pt_rect(va[0], va[1], vb)
            if ta == "rect" and tb == "seg":
                return seg_rect(vb[0], vb[1], vb[2], vb[3], va)
            if ta == "seg" and tb == "rect":
                return seg_rect(va[0], va[1], va[2], va[3], vb)
            if ta == "pt" and tb == "pt":
                return (abs(va[0] - vb[0]) <= va[2] + vb[2] + TOL and
                        abs(va[1] - vb[1]) <= va[2] + vb[2] + TOL)
            if ta == "pt" and tb == "seg":
                return seg_rect(vb[0], vb[1], vb[2], vb[3],
                                (va[0] - va[2], va[1] - va[2],
                                 va[0] + va[2], va[1] + va[2]))
            if ta == "seg" and tb == "pt":
                return seg_rect(va[0], va[1], va[2], va[3],
                                (vb[0] - vb[2], vb[1] - vb[2],
                                 vb[0] + vb[2], vb[1] + vb[2]))
            # seg-seg: endpoint-in-rect test, conservative
            ra = (min(va[0], va[2]), min(va[1], va[3]),
                  max(va[0], va[2]), max(va[1], va[3]))
            rb = (min(vb[0], vb[2]), min(vb[1], vb[3]),
                  max(vb[0], vb[2]), max(vb[1], vb[3]))
            return overlaps(ra, rb)

        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                if uf.find(items[i][0]) == uf.find(items[j][0]):
                    continue
                if touch(items[i], items[j]):
                    uf.union(items[i][0], items[j][0])

        nis = len({uf.find(k) for (k, _) in items})
        pl = pads.get(nm, [])
        if len(pl) < 2:
            return False, nis, "only %d pad" % len(pl)
        ok = uf.find(("P", 0)) == uf.find(("P", 1))
        return ok, nis, "%s.%s - %s.%s" % (pl[0][0], pl[0][1], pl[1][0], pl[1][1])

    print(f"{'pair':<26} {'islands':>8}  state            ends")
    total = good = 0
    for bus, pairs in BUSES.items():
        print(f"\n{bus}")
        for p, n in pairs:
            for nm in (p, n):
                total += 1
                ok, nis, ends = connected(nm)
                if ok:
                    good += 1
                print(f"  {nm:<24} {nis:>8}  "
                      f"{'COMPLETE' if ok else 'NOT CONNECTED':<16} {ends}")
    print(f"\nlane nets electrically complete: {good} / {total}")
    return 0 if good == total else 1


if __name__ == "__main__":
    sys.exit(main())