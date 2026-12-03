"""Measure a routed board: DRC census under project rules, plus a copper census.

WHY THIS IS NARROW ON PURPOSE

The first version of this file also implemented its own union-find connectivity
check. It was removed rather than fixed: the layer-span logic was muddled, and a
connectivity number from a half-checked implementation is worse than no number,
because it looks like evidence. Connectivity on this project is measured by
`route_coverage.py`, which has been cross-checked against DRC row counts; this
tool does not duplicate it.

What it does do, and why each part is not redundant:

1. **kicad-cli DRC with the project rules applied.** kicad-cli only uses a
   project's rules when the board's file stem matches a `.kicad_dru` and a
   `.kicad_pro` in the same directory. Without that, the same board reads about a
   thousand phantom violations (measured here: ~1200 against a clean census), and
   the numbers look like a board problem when they are a tooling problem.
2. **A category census, never the headline total.** kicad-cli caps some rules at
   199 markers per run -- proven on this project by deleting 100 dangling tracks
   and watching the count not move -- so `Found N violations` is a lower bound.
3. **A geometry census** (footprints, pads, segments, vias, zones), because a
   router that writes tracks but drops the zones has "more copper" and worse
   electrical behaviour, and only the census shows that.

Usage: measure_route.py <board.kicad_pcb> [<out.json>]
"""
import json
import os
import shutil
import subprocess
import sys

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = os.path.join(ROOT, "kicad", "small-board")
CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
TAG = "__measure"


def census(board):
    fps = list(board.GetFootprints())
    tracks = list(board.GetTracks())
    return {
        "footprints": len(fps),
        "pads": sum(len(list(f.Pads())) for f in fps),
        "tracks": len(tracks),
        "segments": sum(1 for t in tracks if not isinstance(t, pcbnew.PCB_VIA)),
        "vias": sum(1 for t in tracks if isinstance(t, pcbnew.PCB_VIA)),
        "microvias": sum(1 for t in tracks if isinstance(t, pcbnew.PCB_VIA)
                         and t.GetDrillValue() < 150000),
        "zones": len(list(board.Zones())),
        "nets_with_tracks": len({t.GetNetCode() for t in tracks
                                 if t.GetNetCode() > 0}),
    }


def drc(src, out_json):
    """Run DRC with the project rules copied in beside a matching stem."""
    made = []
    proj_copy = os.path.join(PROJ, TAG + ".kicad_pcb")
    for ext in (".kicad_dru", ".kicad_pro"):
        origin = os.path.join(PROJ, "small-board" + ext)
        dest = os.path.join(PROJ, TAG + ext)
        if os.path.exists(origin):
            shutil.copyfile(origin, dest)
            made.append(dest)
    # overwrite any stale copy, so a failed previous run cannot be measured twice
    if os.path.exists(proj_copy):
        os.remove(proj_copy)
    shutil.copyfile(src, proj_copy)
    made.append(proj_copy)
    try:
        r = subprocess.run([CLI, "pcb", "drc", "--severity-all", "--units", "mm",
                            "--format", "json", "--output", out_json, proj_copy],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("kicad-cli drc rc=%d %s %s"
                               % (r.returncode, r.stdout[-400:], r.stderr[-400:]))
        return json.load(open(out_json, encoding="utf-8"))
    finally:
        for p in made:
            try:
                os.remove(p)
            except OSError:
                pass


def main(argv):
    if not argv:
        print("usage: measure_route.py <board.kicad_pcb> [out.json]")
        return 2
    src = argv[0]
    if not os.path.isabs(src):
        src = os.path.join(ROOT, src)
    out_json = argv[1] if len(argv) > 1 else os.path.join(ROOT, "work", "measure.json")
    drc_json = os.path.join(ROOT, "work", "measure-drc.json")

    board = pcbnew.LoadBoard(src)
    c = census(board)
    print("board           %s" % os.path.basename(src))
    for k in ("footprints", "pads", "segments", "vias", "microvias", "zones",
              "nets_with_tracks"):
        print("%-15s %d" % (k, c[k]))

    rep = drc(src, drc_json)
    viol = rep.get("violations", [])
    unconn = rep.get("unconnected_items", [])
    counts = {}
    for v in viol:
        counts[v.get("type", "?")] = counts.get(v.get("type", "?"), 0) + 1
    errors = [v for v in viol if v.get("severity") == "error"]
    print("DRC violations  %d (errors %d)   unconnected %d"
          % (len(viol), len(errors), len(unconn)))
    for k in sorted(counts, key=lambda k: -counts[k]):
        print("   %-24s %d" % (k, counts[k]))
    for v in errors[:8]:
        print("   ERROR [%s] %s" % (v.get("type"), v.get("description", "")[:110]))

    out = dict(c)
    out.update({"board": src,
                "drc_violations": len(viol),
                "drc_errors": len(errors),
                "drc_unconnected": len(unconn),
                "drc_census": counts})
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print("wrote %s" % out_json)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))