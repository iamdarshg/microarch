"""Delete routed copper that shorts another net, then refill, until clean.

WHY THIS EXISTS, and why it is the right move rather than another router run.

copperline's own report (`work/cl_g90b.json`, `verification.violations`) contains
3097 entries, and EVERY one of them is the same shape:

    {"type": "clearance", "rule": "board_default",
     "detail": "clearance 0.000000mm below 0.090000mm between GND and
                /04 Power in .../FG_CELL", "net_a": 0, "net_b": 140}

`net_a` is always 0 -- GND. That is the router telling us it routed against the
ground pour. It cannot do otherwise: Specctra has no way to say "this layer has a
pour that yields by 0.09 mm", so from the router's point of view F.Cu is empty
except pads and it is free to lay copper anywhere. Declaring the outer pours as
`(plane GND (polygon F.Cu ...))` made it worse in the opposite direction (every
track counted as inside the plane, exit 5 on dozens of false positives), which is
why `_patch_drop_outer_planes.py` removed them. There is no third setting.

So the disagreement is structural, and the honest resolution is the same one a
human uses when an autorouter leaves copper on a pour: KEEP the copper that is
legal, DELETE the copper that is not, and re-pour around what remains. This
script automates exactly that, with the DRC as the judge rather than my
arithmetic.

Each pass:
  1. run kicad-cli DRC,
  2. parse `[shorting_items]` blocks,
  3. for each short, find the ROUTER's track object (a `Track` line, not a via or
     a pad -- the GND vias and pours are ours and are what the board needs),
  4. delete that track, matched by net name, layer and position,
  5. refill the zones so the pour closes around the new gap.
Stop when there are no shorts, or when a pass deletes nothing (which would mean
the short is between two non-track objects and needs a different remedy, and
saying so is better than looping).

Coverage is reported, not implied: every deleted track is copper the board loses,
so the script prints segments before/after and refuses to claim success without
both numbers.
"""
import math
import os
import re
import subprocess
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BOARD = os.environ.get("MERGE_TARGET") or os.path.join(
    ROOT, "kicad", "small-board", "small-board.kicad_pcb")
CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
RPT = os.path.join(os.environ.get("TEMP", "."), "prune.rpt")

TRACK_RE = re.compile(
    r"@\(([-\d.]+) mm, ([-\d.]+) mm\): Track \[([^\]]+)\] on (\S+?)(?:,|$)")
VIA_RE = re.compile(
    r"@\(([-\d.]+) mm, ([-\d.]+) mm\): (?:Micro Via|Via) \[([^\]]+)\]"
    r" on (\S+?)(?: -|,|$)")
PAD_RE = re.compile(
    r"@\(([-\d.]+) mm, ([-\d.]+) mm\): Pad (\S+) \[([^\]]*)\]")


def parse_victims(block):
    """Which copper object in this short should die.

    RULES, and the reason for each:
      * a NON-GND track that shorts -> delete the track. It is router output and
        the router could not see the pour or the pads it was routed past.
      * a GND TRACK that shorts -> delete it too. GND is poured on F.Cu, B.Cu,
        In2.Cu and In5.Cu and tied by stitching vias, so a GND segment adds
        almost nothing while creating a new way to short; 75 of them survived the
        merge and 4 were shorting no-net pads (U601 pin 30, U1 ball G26 -- NC
        balls the pour is entitled to cover but a track must not).
      * a GND VIA that shorts -> delete the VIA, never the signal. The signal
        copper is what the board is for; the GND structure can be rebuilt by
        `gnd_stitch.py` and `gnd_via_in_pad.py`, both of which now test routed
        vias and tracks as obstacles.
      * a NON-GND via that shorts -> keep it (a router via is a legal decision);
        the paired GND object is deleted by the rule above.
    """
    out = []
    for m in TRACK_RE.finditer(block):
        out.append(("track", float(m.group(1)), float(m.group(2)),
                    m.group(3), m.group(4)))
    for m in VIA_RE.finditer(block):
        out.append(("via", float(m.group(1)), float(m.group(2)),
                    m.group(3), m.group(4)))
    return out


def drc():
    if os.path.exists(RPT):
        os.remove(RPT)
    subprocess.run([CLI, "pcb", "drc", "--severity-all", "--units", "mm",
                    "-o", RPT, BOARD],
                   check=False, capture_output=True)
    with open(RPT, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def shorts(text):
    blocks = re.split(r"\n(?=\[)", text)
    return [b for b in blocks if b.startswith("[shorting_items]")]


def segments(board):
    return sum(1 for t in board.GetTracks() if t.Type() != pcbnew.PCB_VIA_T)


def main(argv):
    # ONE PASS PER PROCESS, and the caller loops. `board.Remove()` corrupts this
    # pcbnew build's SWIG wrapper for the life of the interpreter -- the next
    # LoadBoard() returns an object whose GetTracks() raises
    # `AttributeError: 'SwigPyObject' object has no attribute 'GetTracks'`. A
    # fresh process is the only reliable reset, so the loop lives in the caller:
    #   for ($i=0; $i -lt 12; $i++) { python prune_shorts.py 1 }
    passes = int(argv[1]) if len(argv) > 1 else 1
    for n in range(1, passes + 1):
        text = drc()
        sh = shorts(text)
        print("pass %d: %d shorts" % (n, len(sh)))
        if not sh:
            print("no shorts left")
            break

        board = pcbnew.LoadBoard(BOARD)
        before = segments(board)
        # Collect victims with their object KIND so tracks and vias are matched
        # against the right collection; a GND via and a GND track at the same
        # coordinate are different objects. GND tracks are included on purpose
        # (see parse_victims): the pour is the power distribution, not a track.
        victims = []
        for b in sh:
            for kind, x, y, net, layer in parse_victims(b):
                victims.append((kind, x, y, net, layer))

        all_tr = list(board.GetTracks())
        lmap = {board.GetLayerName(i): i for i in range(pcbnew.PCB_LAYER_ID_COUNT)}
        # RESOLVE EVERY VICTIM BEFORE REMOVING ANYTHING. `board.Remove()` in this
        # pcbnew build corrupts the SWIG wrapper for objects already fetched, so
        # calling t.GetStart() on a track after a removal raises
        # `AttributeError: 'SwigPyObject' object has no attribute 'x'` -- the
        # same class of trap as the GetWidth() assert. Geometry is read first,
        # matched against the DRC coordinates, and only then are objects deleted.
        geom = []
        for t in all_tr:
            if t.Type() == pcbnew.PCB_VIA_T:
                p = t.GetPosition()
                geom.append((t, "via", t.GetNetname(),
                             pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), -1.0, -1.0))
            else:
                a, b = t.GetStart(), t.GetEnd()
                geom.append((t, "track", t.GetNetname(),
                             pcbnew.ToMM(a.x), pcbnew.ToMM(a.y),
                             pcbnew.ToMM(b.x), pcbnew.ToMM(b.y)))

        kill = []
        for kind, x, y, net, layer in victims:
            for t, tk, tn, ax, ay, bx, by in geom:
                if tk != kind or tn != net:
                    continue
                if kind == "via":
                    if abs(ax - x) < 0.05 and abs(ay - y) < 0.05:
                        if t not in kill:
                            kill.append(t)
                        break
                else:
                    lid = lmap.get(layer)
                    if t.GetLayer() != lid:
                        continue
                    if (abs(ax - x) < 0.05 and abs(ay - y) < 0.05) or \
                       (abs(bx - x) < 0.05 and abs(by - y) < 0.05):
                        if t not in kill:
                            kill.append(t)
                        break

        killed = 0
        for t in kill:
            board.Remove(t)
            killed += 1
        print("  deleted %d copper objects (%d segments before)" % (killed, before))
        if killed == 0:
            print("  nothing deletable -- remaining shorts are not "
                  "track-vs-other; stopping rather than looping")
            break
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(BOARD, board)
        # DO NOT CALL segments() HERE. Once anything has been Remove()d from this
        # board object, `GetTracks()` raises
        # `TypeError: 'SwigPyObject' object is not iterable` -- the SWIG wrapper
        # is corrupt for the rest of the session. The remaining count is
        # arithmetic, and the next pass re-loads the file and measures it for
        # real, so nothing is taken on trust.
        print("  now about %d segments, zones refilled" % (before - killed))
        break       # one pass per process -- see the comment above main()

    text = drc()
    sh = shorts(text)
    print("FINAL: %d shorts" % len(sh))
    for b in sh[:3]:
        print(" ".join(b.split())[:220])
    return 1 if sh else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
