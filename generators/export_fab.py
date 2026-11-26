"""Export every fabrication and assembly deliverable from the finished board.

One script, run once, so that what is in `fab/` is always the same board that
`kicad/small-board/small-board.kicad_pcb` holds. Running the exports by hand is
how a Gerber set ends up older than the board it came from.

Outputs
  fab/gerbers/*.gbr          one per copper/mask/silk/paste layer + outline
  fab/*.drl                  Excellon drill and slots
  fab/centroid.csv           pick-and-place, both sides, mm, board origin
  fab/assembly-top.svg       assembly drawing, top
  fab/assembly-bottom.svg    assembly drawing, bottom
  fab/step/small-board.step  3D for mechanical check
  fab/fab-package.zip        everything above, zipped for the fab quote

Every step checks its own exit code. A silent failure here produces a folder that
looks like a fab package and is missing a layer.
"""
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
PRO = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pro")
FAB = os.path.join(ROOT, "fab")
GERB = os.path.join(FAB, "gerbers")
KCLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"

COPPER = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu",
          "B.Cu"]
LAYERS = COPPER + [
    "F.Paste", "B.Paste", "F.SilkS", "B.SilkS", "F.Mask", "B.Mask",
    "Edge.Cuts", "F.Fab", "B.Fab", "User.Drawings", "User.Comments",
]


def run(args, label):
    print("  %-24s" % label, end="", flush=True)
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        print("FAILED rc=%d" % r.returncode)
        for line in (r.stdout + r.stderr).splitlines()[-12:]:
            print("      " + line)
        raise SystemExit("%s failed" % label)
    print("ok")
    return r.stdout


def main():
    if not os.path.exists(BOARD):
        raise SystemExit("no board at %s" % BOARD)
    os.makedirs(GERB, exist_ok=True)
    # KiCad 9 can emit either protelean names (.gtl/.gbl/...) or one .gbr per
    # layer, and a run that switches convention leaves the OLD set behind. Two
    # namings in one archive is a trap: a fab that picks the stale .gbr set gets
    # a board with no ground planes (measured: In1/In3/In4/In6 at 1 461 B versus
    # 13 526/20 851 B for the poured ones). Clear the directory so exactly one
    # convention survives each export.
    stale = 0
    for name in os.listdir(GERB):
        if name.lower().endswith((".gbr", ".gtl", ".gbl", ".gts", ".gbs",
                                  ".gto", ".gbo", ".gtp", ".gbp", ".gm1",
                                  ".g1", ".g2", ".g3", ".g4", ".g5", ".g6")):
            os.remove(os.path.join(GERB, name))
            stale += 1
    if stale:
        print("removed %d stale gerber(s) so only one naming survives" % stale)
    print("exporting from %s" % os.path.basename(BOARD))

    run([KCLI, "pcb", "export", "gerbers", "-o", GERB + os.sep,
         "--layers", ",".join(LAYERS),
         "--precision", "6", BOARD], "gerbers")
    # -o is an output DIRECTORY for drill, and the coordinate precision flag is
    # --gerber-precision (there is no --precision here). Both were wrong once and
    # the failure message was 12 lines of --help.
    run([KCLI, "pcb", "export", "drill", "-o", FAB + os.sep,
         "--format", "excellon", "--excellon-units", "mm",
         "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2",
         "--gerber-precision", "6", BOARD], "drill")
    # -o here is a FILE, and it is used verbatim: passing "fab\centroid" wrote a
    # file literally named `centroid` with no extension next to the .csv, which
    # the zip then carried as an extensionless blob.
    run([KCLI, "pcb", "export", "pos", "-o", os.path.join(FAB, "centroid.csv"),
         "--format", "csv", "--units", "mm", "--side", "both",
         "--use-drill-file-origin", "--smd-only", BOARD], "centroid")
    run([KCLI, "pcb", "export", "svg", "-o", os.path.join(FAB, "assembly-top.svg"),
         "--layers", "F.SilkS,F.Fab,Edge.Cuts,F.Mask", "--page-size-mode", "2",
         "--exclude-drawing-sheet", "--black-and-white", BOARD], "assembly top")
    run([KCLI, "pcb", "export", "svg", "-o", os.path.join(FAB, "assembly-bottom.svg"),
         "--layers", "B.SilkS,B.Fab,Edge.Cuts,B.Mask", "--page-size-mode", "2",
         "--exclude-drawing-sheet", "--black-and-white", "--mirror", BOARD],
        "assembly bottom")

    step_dir = os.path.join(FAB, "step")
    os.makedirs(step_dir, exist_ok=True)
    run([KCLI, "pcb", "export", "step", "-o", os.path.join(step_dir,
         "small-board.step"), "--subst-models", "--no-dnp", BOARD], "step")

    # Schematic PDFs: one per sheet plus the whole project, because "the
    # schematic" in a fab package means the reader can follow it without KiCad.
    pdf_dir = os.path.join(FAB, "schematic")
    os.makedirs(pdf_dir, exist_ok=True)
    run([KCLI, "sch", "export", "pdf", "-o", os.path.join(pdf_dir,
         "small-board-schematic.pdf"), "--exclude-drawing-sheet",
         os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_sch")],
        "schematic pdf")

    # zip the lot
    zpath = os.path.join(FAB, "fab-package.zip")
    if os.path.exists(zpath):
        os.remove(zpath)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for base in (GERB, FAB, step_dir, pdf_dir):
            for name in sorted(os.listdir(base)):
                p = os.path.join(base, name)
                if not os.path.isfile(p):
                    continue
                if os.path.abspath(p) == os.path.abspath(zpath):
                    continue
                arc = os.path.relpath(p, FAB)
                z.write(p, arc)
    print("  %-24sok  %d entries" % ("package",
                                     len(zipfile.ZipFile(zpath).namelist())))
    print("\nfab package: %s (%.1f MB)"
          % (zpath, os.path.getsize(zpath) / 1e6))
    return 0


if __name__ == "__main__":
    sys.exit(main())