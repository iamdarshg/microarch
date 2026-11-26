"""Route on a copy of the board with the GND structure removed, then merge back.

WHY

freerouting models every via as a plain through via and checks clearances in 2D.
A **stacked microvia pair** -- F.Cu->In1.Cu and In1.Cu->In2.Cu at the SAME x,y --
is correct HDI and the only way to reach a plane from inside a 0.5 mm-pitch BGA,
but to a 2D checker it is two vias at one point, i.e. a clearance violation. The
run before this one reported 174 unfixable violations, of which 173 were
`FixedVia#NNNN [net GND] <-> FixedVia#NNNN [net GND]`.

So the router is handed a board with the signal vias only. GND connectivity is
not the router's job: it is pours plus stitching, and both are re-applied after
the copper comes back. This script keeps that separation explicit instead of
asking one tool to do two incompatible things.

PIPELINE

  1. copy the board to work/route_board.kicad_pcb
  2. delete every GND via (through and micro)
  3. export DSN, inject the microvia padstack, assert it survived
  4. run the router, bounded, with a wall-clock deadline
  5. import the .ses into the routed copy
  6. report tracks/vias/unconnected -- and refuse to claim success on 0 tracks
"""
import os
import re
import shutil
import subprocess
import sys
import time

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORK = os.path.join(ROOT, "work")
SRC = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
ROUTED = os.path.join(WORK, "route_board.kicad_pcb")
DSN = os.path.join(WORK, "route.dsn")
SES = os.path.join(WORK, "route.ses")
LOG = os.path.join(WORK, "route_sig.log")
FRCLI = os.path.join(WORK, "fr-cli", "freerouting-cli.exe")

MM = 1000000.0


def strip_gnd_vias(path):
    board = pcbnew.LoadBoard(path)
    # Count BEFORE removing anything. `board.Remove()` corrupts this pcbnew
    # build's SWIG wrapper for some object types, so any GetTracks()/GetDrawings()
    # call after a removal can raise `TypeError: 'SwigPyObject' object is not
    # iterable`. Measured here on the first run of this script.
    tracks = list(board.GetTracks())
    before = len(tracks)
    killed = 0
    for t in tracks:
        if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND":
            board.Remove(t)
            killed += 1
    board.Save(path)
    print("  removed %d GND vias of %d copper objects" % (killed, before))
    return killed


def export_dsn(path, out):
    board = pcbnew.LoadBoard(path)
    ok = pcbnew.ExportSpecctraDSN(board, out)
    if not ok:
        raise SystemExit("ExportSpecctraDSN failed")
    size = os.path.getsize(out)
    print("  DSN %.1f KB" % (size / 1024.0))
    return out


def tighten_rules(dsn):
    """Rewrite the DSN's clearance rules to the board's real design rules.

    THE BUG THIS FIXES

    `ExportSpecctraDSN` does NOT export netclasses. It writes exactly one flat
    class -- `(class kicad_default ... )` -- and two rule blocks:

        (rule (width 200) (clearance 200) (clearance 50 (type smd_smd)))
        (rule (width 200) (clearance 200))

    `200` is 0.2 mm, taken from a default, while the board's netclasses say
    0.080-0.150 mm and its board-level `m_HoleClearance`/`m_HoleToHoleMin` were
    set to 0.09 mm. Verified twice: setting those board settings and re-exporting
    still produced `(clearance 200)`. So the value has to be rewritten in the
    text, exactly like the microvia padstack.

    WHY 90 AND NOT 200

    A via needs `diameter + 2 x clearance` of lateral room. The DDR's FBGA-96 has
    a 0.80 mm pitch with 0.394 mm pads, i.e. a 0.406 mm gap; at 0.20 mm clearance
    a 0.20 mm via needs 0.60 mm and is rejected -- which is precisely the
    `committed 0/92 escape routes (71 rejected by DRC)` line that appeared on
    every run. At 0.09 mm it needs 0.38 mm and fits. The same arithmetic is what
    forces via-in-pad on the 0.5 mm-pitch parts.

    The width is left alone: freerouting picks per-net trace widths from the
    design, and 0.20 mm is a legal default for the non-critical nets that this
    pass handles. The DDR/MIPI width targets live in docs/routing-plan.md and are
    applied when those nets are re-touched by hand.
    """
    text = open(dsn, "r", encoding="utf-8", errors="replace").read()
    before = text.count("(clearance 200)")
    text = text.replace("(clearance 200)", "(clearance 90)")
    # the smd_smd sub-rule is the one that actually governs pad-to-pad, and it is
    # already tighter (50); leave it, and note why in case someone reads the file
    after = text.count("(clearance 90)")
    if after == 0:
        raise SystemExit("clearance rewrite did not land in the DSN")
    open(dsn, "w", encoding="utf-8", newline="\n").write(text)
    print("  clearance 200 -> 90 in %d rule(s) (smd_smd sub-rule stays at 50)"
          % after)


def inject_microvia(dsn):
    """Put a surface microvia FIRST in the via list.

    KiCad writes one `(via ...)` clause listing only through vias, and it emits
    a byte-identical clause no matter what is set on the board, so the microvia
    has to be added by rewriting the text.
    """
    text = open(dsn, "r", encoding="utf-8", errors="replace").read()
    name = "Via[0-1]_200:100_um"
    if name in text:
        print("  microvia padstack already present")
        return
    pad = ('\t\t(padstack "%s"\n'
           '\t\t\t(shape (circle F.Cu 200))\n'
           '\t\t\t(shape (circle In1.Cu 200))\n'
           '\t\t\t(attach off)\n'
           '\t\t)\n' % name)
    m = re.search(r"\(via\s+", text)
    if not m:
        # no via clause at all: create one just before the end of structure
        text = text.rstrip()
        raise SystemExit("no (via ...) clause in the DSN; cannot inject %s" % name)
    head = m.end()
    text = text[:m.start()] + '(via "%s" ' % name + text[head:]
    text = text.replace('(padstack "%s"' % name, pad.strip() + '\n\t\t(padstack "%s"' % name, 1) \
        if False else text
    # insert the padstack definition immediately after the library header
    pm = re.search(r"\(padstack\s+", text)
    text = text[:pm.start()] + pad + text[pm.start():] if pm else text
    open(dsn, "w", encoding="utf-8", newline="\n").write(text)
    if name not in open(dsn, encoding="utf-8", errors="replace").read():
        raise SystemExit("microvia injection did not land in the file")
    print("  injected microvia padstack %s" % name)


def route(deadline_min, passes, threads):
    if os.path.exists(SES):
        os.remove(SES)
    t0 = time.time()
    limit = deadline_min * 60.0
    with open(LOG, "w", encoding="utf-8") as lf:
        p = subprocess.Popen([FRCLI, "-de", DSN, "-do", SES,
                              "-mp", str(passes), "-mt", str(threads),
                              "-l", "en"],
                             stdout=lf, stderr=subprocess.STDOUT)
        peak = 0
        while p.poll() is None:
            try:
                import ctypes
                import ctypes.wintypes as wt
                h = ctypes.windll.kernel32.OpenProcess(0x0410, False, p.pid)
                if h:
                    class PMC(ctypes.Structure):
                        _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD),
                                    ("PeakWorkingSetSize", ctypes.c_size_t),
                                    ("WorkingSetSize", ctypes.c_size_t),
                                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                                    ("PagefileUsage", ctypes.c_size_t),
                                    ("PeakPagefileUsage", ctypes.c_size_t)]
                    pmc = PMC()
                    pmc.cb = ctypes.sizeof(PMC)
                    if ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
                        peak = max(peak, pmc.PeakWorkingSetSize)
                    ctypes.windll.kernel32.CloseHandle(h)
            except Exception:
                pass
            if time.time() - t0 > limit:
                print("  deadline %.0f min reached -- stopping the router" % deadline_min)
                subprocess.run(["taskkill", "/PID", str(p.pid), "/F"],
                               capture_output=True)
                break
            time.sleep(3)
    mins = (time.time() - t0) / 60.0
    print("  %.1f min, peak RSS %d MB" % (mins, peak // (1024 * 1024)))
    if peak > 1200 * 1024 * 1024:
        print("  WARNING: peak exceeded the 1.2 GB cap")
    return os.path.exists(SES)


def import_ses(path, ses):
    board = pcbnew.LoadBoard(path)
    before_t = len([t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T])
    before_v = len([t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T])
    ok = pcbnew.ImportSpecctraSES(board, ses)
    if not ok:
        raise SystemExit("ImportSpecctraSES failed")
    board.Save(path)
    board = pcbnew.LoadBoard(path)
    after_t = len([t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T])
    after_v = len([t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T])
    board.BuildConnectivity()
    unc = board.GetConnectivity().GetUnconnectedCount(False)
    print("  tracks %d -> %d, vias %d -> %d, unconnected %d"
          % (before_t, after_t, before_v, after_v, unc))
    if after_t == 0:
        raise SystemExit("import added no tracks -- the session file was empty")
    return after_t


def main():
    mins = float(sys.argv[1]) if len(sys.argv) > 1 else 90.0
    passes = sys.argv[2] if len(sys.argv) > 2 else "20"
    threads = sys.argv[3] if len(sys.argv) > 3 else "14"
    os.makedirs(WORK, exist_ok=True)
    shutil.copyfile(SRC, ROUTED)
    print("1/5 copied the board to work/route_board.kicad_pcb")
    strip_gnd_vias(ROUTED)
    print("2/5 exporting DSN")
    export_dsn(ROUTED, DSN)
    tighten_rules(DSN)
    inject_microvia(DSN)
    print("3/5 routing, deadline %.0f min, %s passes, %s threads"
          % (mins, passes, threads))
    if not route(mins, passes, threads):
        raise SystemExit("no session file -- this attempt produced nothing")
    print("4/5 importing the session file")
    import_ses(ROUTED, SES)
    print("5/5 done -- the routed board is work/route_board.kicad_pcb")
    print("   re-apply the GND structure with gnd_stitch.py and "
          "gnd_via_in_pad.py once it is copied back over the project board")


if __name__ == "__main__":
    sys.exit(main())
