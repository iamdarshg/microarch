"""How many fanout vias must be removed to open a lane channel?

The measurement that makes this necessary: a lane centre needs
CLR + TRACK_W/2 + via_radius + GRID_PAD = 0.3197 mm of keep-out around every
via. Two fanout vias at 0.50 mm pitch therefore have OVERLAPPING keep-outs
(0.639 > 0.500), so a column of fanout vias is a sealed wall -- no lane can
pass between two neighbours no matter what layer it is on, because a via
pierces every layer. That is why every A* run returned "no path" while the
raw free-cell fraction looked healthy (67 % of In1 inside the SoC field).

A person does not fan out every ball. They leave channels. This tool measures
the cheapest channel: for each candidate x-band, how many existing vias would
have to be deleted to make In1 continuous from the ball row down to the
connector region, and which nets they belong to.

Usage: python open_channel.py <board> [--width 1.2] [--y0 20.6] [--y1 10.0]
"""
import sys
import collections

sys.path.insert(0, r"generators")
import pcbnew  # noqa: E402
import route_short as RS  # noqa: E402

STEP = 0.10


def main():
    board_path = sys.argv[1]

    def arg(name, default):
        return float(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default

    band = arg("--width", 1.2)
    y0 = arg("--y0", 20.9)
    y1 = arg("--y1", 9.0)
    xlo, xhi = arg("--x0", 0.5), arg("--x1", 41.6)

    b, pads, pad_rect, other_rect, segs, vias = RS.load(board_path)
    keep_r = RS.CLR + RS.TRACK_W / 2 + RS.VIA_DIA / 2 + RS.GRID_PAD

    # obstacles that are NOT vias, on In1: pads and tracks. Vias are the variable.
    obstacles = []
    for (r, nm, cu) in other_rect:
        if pcbnew.In1_Cu in cu:
            obstacles.append(("rect", r, nm))
    for nm, ss in segs.items():
        for (sx, sy, ex, ey, lay, hw) in ss:
            if lay == pcbnew.In1_Cu:
                obstacles.append(("seg", (sx, sy, ex, ey, hw), nm))

    def cell(x, y):
        return int(round(x / STEP)), int(round(y / STEP))

    n = int(round(RS.BOARD_M / STEP)) + 1
    base = bytearray(b"\x01" * (n * n))

    def kill(x, y):
        i, j = cell(x, y)
        if 0 <= i < n and 0 <= j < n:
            base[i * n + j] = 0

    def stamp_rect(x0, y0_, x1, y1_, g):
        i0 = max(0, int((x0 - g) / STEP) - 1)
        i1 = min(n - 1, int((x1 + g) / STEP) + 1)
        j0 = max(0, int((y0_ - g) / STEP) - 1)
        j1 = min(n - 1, int((y1_ + g) / STEP) + 1)
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                if x0 - g <= i * STEP <= x1 + g and y0_ - g <= j * STEP <= y1_ + g:
                    base[i * n + j] = 0

    m = RS.EDGE + RS.TRACK_W / 2
    for i in range(n):
        for j in range(n):
            x, y = i * STEP, j * STEP
            if x < m or y < m or x > RS.BOARD_M - m or y > RS.BOARD_M - m:
                base[i * n + j] = 0

    grow = RS.CLR + RS.TRACK_W / 2 + RS.GRID_PAD
    for kind, r, nm in obstacles:
        if kind == "rect":
            stamp_rect(r[0], r[1], r[2], r[3], grow)
        else:
            ax, ay, bx, by, hw = r
            steps = max(1, int(((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5 / (STEP * 0.5)))
            for k in range(steps + 1):
                t = k / float(steps)
                px, py = ax + (bx - ax) * t, ay + (by - ay) * t
                stamp_rect(px, py, px, py, grow + hw)

    # vias below y0 and above y1 are irrelevant to the crossing
    cand = [(vx, vy, nm) for (vx, vy, dia, nm) in vias if y1 - 1.5 <= vy <= y0 + 1.5]
    print("vias in the crossing band: %d" % len(cand))

    def in_band(x, yy):
        return yy <= y0 + 0.3 and yy >= y1 - 0.3

    results = []
    x = xlo
    while x <= xhi - band:
        hits = [c for c in cand if x - keep_r <= c[0] <= x + band + keep_r
                and in_band(c[0], c[1])]
        results.append((len(hits), round(x, 2), hits))
        x += 0.20
    results.sort(key=lambda t: t[0])
    print("\ncheapest channels (vias to delete, x-start, nets):")
    for cnt, x0, hits in results[:5]:
        nets = sorted(set(h[2] for h in hits))
        print("  %3d vias  x %.2f..%.2f  nets %s"
              % (cnt, x0, x0 + band, [n_.split("/")[-1] for n_ in nets][:10]))
    return 0


if __name__ == "__main__":
    sys.exit(main())