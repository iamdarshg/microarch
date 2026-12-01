"""Run kicad-cli DRC on a board from work/ WITH the project rules applied.

WHY THE COPY: kicad-cli applies project rules only when the board sits inside
the project directory next to a .kicad_dru and a .kicad_pro whose basename
matches. The same board DRC'd from work/ reads ~1200 violations against ~1200 on
an untouched baseline, i.e. the numbers differ because the rules are missing,
not because the board is different. So: copy in, DRC, delete all three.

Usage:
    python generators/drc_work.py work/floor4.kicad_pcb [--json]
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = os.path.join(ROOT, "kicad", "small-board")
CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
TAG = "__drc"


def main(argv):
    src = argv[0] if argv else os.path.join(ROOT, "work", "floor4.kicad_pcb")
    if not os.path.isabs(src):
        src = os.path.join(ROOT, src)
    made = []
    try:
        for ext in (".kicad_pcb", ".kicad_dru", ".kicad_pro"):
            origin = os.path.join(PROJ, "small-board" + ext)
            dest = os.path.join(PROJ, TAG + ext)
            if os.path.exists(origin):
                shutil.copyfile(origin, dest)
                made.append(dest)
            elif ext == ".kicad_pcb":
                raise SystemExit("no project board to copy rules from")
        # The board under test replaces the copy.
        shutil.copyfile(src, os.path.join(PROJ, TAG + ".kicad_pcb"))

        out = os.path.join(ROOT, "work", "drc_report.json")
        cmd = [CLI, "pcb", "drc", "--severity-all", "--units", "mm",
               "--format", "json", "--output", out,
               os.path.join(PROJ, TAG + ".kicad_pcb")]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout)
            print(r.stderr)
            return r.returncode
        print(r.stdout.strip())
        rep = json.load(open(out, encoding="utf-8"))
        viol = rep.get("violations", [])
        unconn = rep.get("unconnected_items", [])
        census = {}
        for v in viol:
            census[v.get("type", "?")] = census.get(v.get("type", "?"), 0) + 1
        print("violations %d   unconnected %d" % (len(viol), len(unconn)))
        for k in sorted(census, key=lambda k: -census[k]):
            print("  %-28s %d" % (k, census[k]))
        cy = [v for v in viol if "courtyard" in v.get("type", "")]
        print("courtyard violation rows: %d" % len(cy))
        for v in cy[:6]:
            print("   ", v.get("description", "")[:110])
        return 0
    finally:
        for p in made:
            try:
                os.remove(p)
            except OSError:
                pass


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))