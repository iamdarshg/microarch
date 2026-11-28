"""Regenerate every schematic sheet, then the two post-passes, in the right order.

WHY THIS EXISTS

The sheets are independent generators, but two project-wide properties are only
true *after* all of them have run:

  * `#PWR`/`#FLG` references must be unique across the whole project, and each
    generator counts from zero in its own `Sch` (see `renumber_power_refs.py`);
  * a net that crosses a sheet boundary must be a GLOBAL label on every sheet
    that uses it, and a generator cannot know what the others drew
    (see `fix_cross_sheet_labels.py`).

Both are idempotent, so the safe rule is: never regenerate one sheet by hand and
stop. Run this. It also means the order cannot drift -- each step is listed here
once instead of living in a shell history.

Order matters: sheets -> root (the root lists the child sheets) -> renumber ->
label fix. Renumbering first would be undone by the next sheet run; the label fix
does not touch references, so it can be last.

    python -X utf8 generators/build_schematics.py            # build + post-pass
    python -X utf8 generators/build_schematics.py --fast     # skip the post-pass
"""
import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SHEETS = os.path.join(ROOT, "kicad", "small-board")


def run(script, *args):
    p = subprocess.run([sys.executable, "-X", "utf8", os.path.join(HERE, script)]
                       + list(args), cwd=ROOT, capture_output=True, text=True)
    tail = (p.stdout + p.stderr).strip().splitlines()
    tail = tail[-2:] if tail else []
    print("  %-26s rc=%d  %s" % (script, p.returncode, " | ".join(tail)))
    return p.returncode


def main(argv):
    fast = "--fast" in argv
    order = sorted(os.path.basename(p) for p in glob.glob(os.path.join(HERE, "sheet_*.py"))
                   if not os.path.basename(p).startswith("sheet_root"))
    # 01..13 first, then the root that references them.
    order.sort(key=lambda n: int(n.split("_")[1]))
    order.append("sheet_root.py")

    bad = []
    for name in order:
        if run(name) != 0:
            bad.append(name)
    if bad:
        print("FAILED: %s" % ", ".join(bad))
        return 1

    if not fast:
        for name in ("renumber_power_refs.py", "fix_cross_sheet_labels.py"):
            if run(name, "--apply") != 0:
                return 1

    print("")
    print("sheets written: %d" % len(glob.glob(os.path.join(SHEETS, "*.kicad_sch"))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))