"""Stamp the In1 obstacles into a mask once, then flood-fill from a ball.

Why this exists: `route_bundle.py`'s `Obstacles.blocked()` scans every pad, track,
drill and rect on each call. A 1300 x 1300 flood fill is 1.7 M calls, which at that
cost never returns (measured: a two-net probe was still running after 600 s and had
to be killed). Stamping once makes the fill linear in obstacle size instead.

The question it answers is the one that decides whether the lanes are routable at
all: with the CORRECT pad coordinates, is the connector reachable from the SoC ball
on In1.Cu? An earlier attempt used a wrong start point (6.47, 20.47 is DSI_CLKP,
not DSI_D0P) and therefore proved nothing.

Usage: python flood_in1.py <board> [net ...]
"""
import sys
import collections
import math

sys.path.insert(0, r"generators")
import pcbnew  # noqa: E402
import route_bundle as R  # noqa: E402

STEP = 0.10
CLEAR = R.CLEAR
ESCAPE_R = 0.60   # the disc the router opens at each pad so a via-in-pad can escape
TRACK_R = R.LANE_W / 2.0


def build_mask(obs, step, layer):
    """One bytearray per layer: 1 = free for a lane centre at that cell."""
    board = obs.board
    n = int(round((board - 2 * R.EDGE) / step)) + 1
    ok = bytearray(b"\x01" * (n * n))

    def stamp_disc(cx, cy, rad):
        i0 = max(0, int((cx - rad - R.EDGE) / step) - 1)
        i1 = min(n - 1, int((cx + rad - R.EDGE) / step) + 1)
        j0 = max(0, int((cy - rad - R.EDGE) / step) - 1)
        j1 = min(n - 1, int((cy + rad - R.EDGE) / step) + 1)
        r2 = rad * rad
        for i in range(i0, i1 + 1):
            x = R.EDGE + i * step
            dx2 = (x - cx) ** 2
            if dx2 > r2:
                continue
            base = i * n
            for j in range(j0, j1 + 1):
                y = R.EDGE + j * step
                if dx2 + (y - cy) ** 2 <= r2:
                    ok[base + j] = 0

    def stamp_rect(x0, y0, x1, y1, grow):
        i0 = max(0, int((x0 - grow - R.EDGE) / step) - 1)
        i1 = min(n - 1, int((x1 + grow - R.EDGE) / step) + 1)
        j0 = max(0, int((y0 - grow - R.EDGE) / step) - 1)
        j1 = min(n - 1, int((y1 + grow - R.EDGE) / step) + 1)
        for i in range(i0, i1 + 1):
            base = i * n
            for j in range(j0, j1 + 1):
                ok[base + j] = 0

    def stamp_seg(ax, ay, bx, by, rad):
        steps = max(1, int(math.hypot(bx - ax, by - ay) / (step * 0.5)))
        for k in range(steps + 1):
            t = k / float(steps)
            stamp_disc(ax + (bx - ax) * t, ay + (by - ay) * t, rad)

    for (x0, y0, x1, y1, lays, onet, what) in obs.rects:
        if layer in lays:
            stamp_rect(x0, y0, x1, y1, CLEAR + TRACK_R + step * 0.71)
    for (ax, ay, bx, by, hw, lays, onet, what) in obs.segs:
        if layer in lays:
            # record shape is (ax, ay, bx, by, half_width, layers, net, what) --
            # read straight off obs.segs[0], not guessed
            stamp_seg(ax, ay, bx, by, CLEAR + TRACK_R + hw)
    for (dx, dy, dr, onet, what) in obs.drills:
        stamp_disc(dx, dy, CLEAR + TRACK_R + dr)
    # the edge band
    m = R.EDGE + TRACK_R
    for i in range(n):
        x = R.EDGE + i * STEP
        edge_i = x < m or x > board - m
        for j in range(n):
            y = R.EDGE + j * STEP
            if edge_i or y < m or y > board - m:
                ok[i * n + j] = 0
    return ok, n


def cell(x, y, step):
    return int(round((x - R.EDGE) / step)), int(round((y - R.EDGE) / step))


def flood(ok, n, c0, step):
    seen = bytearray(n * n)
    if ok[c0[0] * n + c0[1]] == 0:
        return seen, 0
    seen[c0[0] * n + c0[1]] = 1
    q = collections.deque([c0])
    cnt = 1
    while q:
        i, j = q.popleft()
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ni, nj = i + di, j + dj
            if ni < 0 or nj < 0 or ni >= n or nj >= n:
                continue
            k = ni * n + nj
            if seen[k] or not ok[k]:
                continue
            seen[k] = 1
            cnt += 1
            q.append((ni, nj))
    return seen, cnt


def main():
    board_path = sys.argv[1]
    want = sys.argv[2:] or ["DSI_D0P", "DSI_CLKP", "DSI_D3P", "CSI_D0P"]
    b = pcbnew.LoadBoard(board_path)
    obs = R.Obstacles(b)
    ok, n = build_mask(obs, STEP, pcbnew.In1_Cu)
    print("In1 mask %d x %d, free cells %d (%.1f %%)"
          % (n, n, ok.count(1), 100.0 * ok.count(1) / (n * n)))
    pads = collections.defaultdict(list)
    for fp in b.GetFootprints():
        for p in fp.Pads():
            nm = p.GetNetname().split("/")[-1]
            if nm in want:
                pos = p.GetPosition()
                pads[nm].append((fp.GetReference(), p.GetNumber(),
                                 pos.x / 1e6, pos.y / 1e6))
    for nm in want:
        if len(pads[nm]) != 2:
            print("%-10s pads %d -- skip" % (nm, len(pads[nm])))
            continue
        a, c = pads[nm]
        ca = cell(a[2], a[3], STEP)
        cc = cell(c[2], c[3], STEP)
        # The pads' own copper is not an obstacle, and the fanout via sits in the
        # pad, so open a small escape disk at each end exactly as the router does.
        for (cx, cy) in ((a[2], a[3]), (c[2], c[3])):
            i0 = max(0, int((cx - ESCAPE_R - R.EDGE) / STEP))
            i1 = min(n - 1, int((cx + ESCAPE_R - R.EDGE) / STEP))
            j0 = max(0, int((cy - ESCAPE_R - R.EDGE) / STEP))
            j1 = min(n - 1, int((cy + ESCAPE_R - R.EDGE) / STEP))
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    if math.hypot(R.EDGE + i * STEP - cx,
                                  R.EDGE + j * STEP - cy) <= ESCAPE_R:
                        ok[i * n + j] = 1
        seen, cnt = flood(ok, n, ca, STEP)
        print("%-10s %s%s(%.2f,%.2f) -> %s%s(%.2f,%.2f)  component %d cells  "
              "goal reachable %s"
              % (nm, a[0], a[1], a[2], a[3], c[0], c[1], c[2], c[3], cnt,
                 bool(seen[cc[0] * n + cc[1]])))
    return 0


if __name__ == "__main__":
    sys.exit(main())


