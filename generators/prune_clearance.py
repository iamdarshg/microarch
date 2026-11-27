"""Delete copper that is closer than the class clearance to another net.

WHY THIS EXISTS. `prune_shorts.py` removes copper that actually shorts. DRC then
still reports `[clearance]` violations, and measuring them separates two very
different things that look identical in a count:

  * `actual < 0.09 mm`  -- real copper too close. Routing copper laid by a region
    router that could not see the other regions' copper. Must be removed: a fab
    cannot make it, and at 0.001 mm it is a latent short.
  * `actual >= 0.09 mm` -- the RULE is stricter than the copper. 258 of these say
    `netclass 'Power' clearance 0.1500 mm` while the copper is 0.09-0.15: the
    Power class exists so rails get wide traces, and its 0.15 mm clearance is a
    choice, not a manufacturing limit (the board's real floor is 0.09, set by the
    0.26 mm pad gap in the 0.5 mm BGA). Those are documented, not deleted.

Deletion rule, same reasoning as `prune_shorts.py`: the moving copper is the
router's output, so remove the TRACK or VIA and keep the pad. A GND track or via
that is too close is also removed, because GND is poured on four layers and tied
by stitching vias - a single segment adds nothing and costs a violation.

ONE PASS PER PROCESS. `board.Remove()` corrupts this pcbnew build's SWIG wrapper
(any later GetTracks() raises `TypeError: 'SwigPyObject' object is not
iterable`), so the caller loops and this script deletes at most one pass.

    set MERGE_TARGET=work\t.kicad_pcb
    python -X utf8 generators/prune_clearance.py 1
"""

import os
import re
import subprocess
import sys

import pcbnew

MM = 1000000.0
KICAD = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
FLOOR = 0.09


def run_drc(board_path, rpt):
    if os.path.exists(rpt):
        os.remove(rpt)
    subprocess.run([KICAD, "pcb", "drc", "--severity-all", "--units", "mm",
                    "-o", rpt, board_path],
                   capture_output=True, text=True, timeout=3600)
    if not os.path.exists(rpt):
        raise SystemExit("DRC WROTE NO REPORT -- refusing to guess")
    return open(rpt, encoding="utf-8", errors="replace").read().splitlines()


def real_clearances(lines):
    """[(actual_mm, [(x, y, kind, net, layer), ...])] for actual < FLOOR."""
    out = []
    for i, ln in enumerate(lines):
        if not ln.startswith("[clearance]"):
            continue
        m = re.search(r"actual ([0-9.]+) mm", ln)
        if not m:
            continue
        act = float(m.group(1))
        if act >= FLOOR - 1e-9:
            continue
        items = []
        for j in range(i + 1, min(i + 8, len(lines))):
            if lines[j].startswith("["):
                break
            s = lines[j]
            if "@(" not in s:
                continue
            pos = re.search(r"@\((?:[\d.-]+), ([\d.-]+) mm, ([\d.-]+) mm\)|"
                            r"@\(([\d.-]+) mm, ([\d.-]+) mm\)", s)
            if not pos:
                continue
            if pos.group(1) is not None:
                x, y = float(pos.group(1)), float(pos.group(2))
            else:
                x, y = float(pos.group(3)), float(pos.group(4))
            kind = None
            for k in ("Micro Via", "Via", "PTH pad", "Track", "Pad", "Zone"):
                if k in s:
                    kind = k
                    break
            net = ""
            nm = re.search(r"\[([^\]]*)\]", s)
            if nm:
                net = nm.group(1)
            items.append((x, y, kind, net))
        if len(items) >= 2:
            out.append((act, items))
    return out


def main(argv):
    passes = int(argv[0]) if argv and argv[0].isdigit() else 1
    path = os.environ.get("MERGE_TARGET") or \
        r"kicad/small-board/small-board.kicad_pcb"
    rpt = os.path.join(os.path.dirname(path) or ".", "prune_clear.rpt")
    total = 0
    for p in range(passes):
        lines = run_drc(path, rpt)
        bad = real_clearances(lines)
        n_short = sum(1 for ln in lines if ln.startswith("[shorting_items]"))
        print("pass %d: %d real clearance violations (<%.2f mm), %d shorts"
              % (p + 1, len(bad), FLOOR, n_short))
        if not bad:
            print("FINAL: 0 real clearance violations")
            return 0
        b = pcbnew.LoadBoard(path)
        # Resolve every copper object ONCE, before any removal.
        tracks, vias = [], []
        for t in b.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T:
                q = t.GetPosition()
                vias.append((t, q.x / MM, q.y / MM, t.GetDrillValue() / MM / 2.0))
            else:
                a, c = t.GetStart(), t.GetEnd()
                tracks.append((t, a.x / MM, a.y / MM, c.x / MM, c.y / MM,
                               t.GetWidth() / MM / 2.0))
        pads = []
        for fp in b.GetFootprints():
            for pad in fp.Pads():
                q = pad.GetPosition()
                pads.append((pad, q.x / MM, q.y / MM,
                             pad.GetDrillSize().x / MM / 2.0))
        doomed = []
        used = set()
        for act, items in bad:
            # the pad never moves; delete the track or via instead
            for x, y, kind, net in items:
                if kind in ("Pad", "PTH pad"):
                    continue
                if kind in ("Via", "Micro Via"):
                    for t, vx, vy, vr in vias:
                        if id(t) in used:
                            continue
                        if abs(vx - x) < 0.02 and abs(vy - y) < 0.02:
                            doomed.append(("via", t))
                            used.add(id(t))
                            break
                elif kind == "Track":
                    best = None
                    for t, ax, ay, bx, by, hw in tracks:
                        if id(t) in used:
                            continue
                        d = min(abs(ax - x) + abs(ay - y), abs(bx - x) + abs(by - y))
                        if d < 0.05 and (best is None or d < best[0]):
                            best = (d, t)
                    if best:
                        doomed.append(("track", best[1]))
                        used.add(id(best[1]))
        n_track = sum(1 for k, _ in doomed if k == "track")
        n_via = len(doomed) - n_track
        print("   deleting %d track(s), %d via(s)" % (n_track, n_via))
        if not doomed:
            print("FINAL: nothing deletable -- remaining violations are pad geometry")
            return 1
        for _k, t in doomed:
            b.Remove(t)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.Save(path)
        total += len(doomed)
    print("FINAL: %d objects removed, real clearance violations continue next pass"
          % total)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))