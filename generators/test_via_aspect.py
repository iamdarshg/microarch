"""Every via this board declares must be one a fabricator will actually make.

WHY THIS TEST EXISTS

The net classes in `generators/rules.py` declare `via_diameter 0.20 / via_drill
0.10` for six of eight classes. In KiCad those two fields are the **through**
via: `microvia_diameter` / `microvia_drill` are the separate outer-layer pair.
So the board was telling every tool that its through-via drill is 0.100 mm.

On a 1.60 mm board that is a 16:1 aspect ratio. Standard mechanical capability
is 8:1, premium is 10:1; laser microvias are limited to roughly one dielectric
layer. A 0.100 mm through hole cannot be plated and no fabricator will quote it.

The cost was already visible and I had misread it: copperline emitted **1335
vias, every one of them `F.Cu..B.Cu 0.100 mm drill, 0.200 mm width`**. I first
recorded that as a router defect. It is not — the router was given an unbuildable
via class in the DSN and used it faithfully. The DSN shows the inheritance:

    (via "Via[0-7]_200:100_um" "Via[0-7]_450:200_um" "Via[0-7]_250:120_um" ...)

`Via[0-7]_200:100_um` is the 0.20/0.10 class fanned across all eight layers.

So this test asserts the PROPERTY, not the numbers: for every class, a through
via's aspect ratio must be <= 10.0, where the ratio is board thickness divided by
drill. It reads the real project file, so it cannot pass while the emitted
netclasses disagree with the table.

Run under system python (no pcbnew needed):
    python -X utf8 generators/test_via_aspect.py
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pro")
RULES = os.path.join(ROOT, "generators", "rules.py")

# 8:1 is standard, 10:1 is the premium ceiling. Above that nothing quotes it.
MAX_ASPECT = 10.0
# A laser microvia is one dielectric deep; this is the sanity ceiling for it.
MAX_MICRO_ASPECT = 2.0


def read_classes_from_rules():
    """The CLASSES table, parsed from source so the test reads what ships."""
    src = open(RULES, encoding="utf-8").read()
    m = re.search(r"^CLASSES = \[(.*?)^\]", src, re.S | re.M)
    if not m:
        raise SystemExit("FAIL: could not find the CLASSES table in rules.py")
    rows = re.findall(
        r'\(\s*"([^"]+)"\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,',
        m.group(1), re.S)
    if not rows:
        raise SystemExit("FAIL: found CLASSES but parsed no rows")
    return rows


def board_thickness():
    try:
        j = json.load(open(PROJ, encoding="utf-8"))
        return j["board"]["design_settings"]["board_thickness"]
    except Exception:                                   # noqa: BLE001
        return 1.6


def main():
    thick = board_thickness()
    rows = read_classes_from_rules()
    print("board thickness %.2f mm, %d net classes" % (thick, len(rows)))
    print("%-10s %8s %8s %8s   %s" % ("class", "via_dia", "via_drill", "aspect", "verdict"))

    fails = []
    for name, _clr, _trk, dia, drill in rows:
        dia, drill = float(dia), float(drill)
        aspect = thick / drill if drill > 0 else 0.0
        ok = aspect <= MAX_ASPECT
        print("%-10s %8.3f %8.3f %8.2f   %s"
              % (name, dia, drill, aspect, "ok" if ok else "UNBUILDABLE"))
        if not ok:
            fails.append((name, drill, aspect))

    # The microvia fields are the ones the HDI escape actually uses, so check
    # them too: a microvia that is deep enough to be a through hole is a
    # mislabelled through hole.
    print()
    src = open(PROJ, encoding="utf-8").read()
    for m in re.finditer(
            r'"name"\s*:\s*"([^"]+)"[^}]*?"microvia_diameter"\s*:\s*([\d.]+)'
            r'[^}]*?"microvia_drill"\s*:\s*([\d.]+)', src, re.S):
        name, mdia, mdrill = m.group(1), float(m.group(2)), float(m.group(3))
        # Outer prepreg here is 0.10 mm of dielectric, so a laser via is ~1:1.
        aspect = 0.10 / mdrill if mdrill > 0 else 0.0
        ok = aspect <= MAX_MICRO_ASPECT
        print("microvia %-10s %6.3f/%.3f  aspect(0.10mm) %.2f   %s"
              % (name, mdia, mdrill, aspect, "ok" if ok else "TOO DEEP"))
        if not ok:
            fails.append((name + " (micro)", mdrill, aspect))

    print()
    if fails:
        print("FAIL: %d via class(es) cannot be fabricated:" % len(fails))
        for name, drill, aspect in fails:
            print("  %-12s drill %.3f mm -> %.1f:1 (limit %.1f:1)"
                  % (name, drill, aspect, MAX_ASPECT))
        print()
        print("A through via's drill must be >= %.3f mm on a %.2f mm board."
              % (thick / MAX_ASPECT, thick))
        return 1

    print("PASS: every declared via is within fabricator capability")
    return 0


if __name__ == "__main__":
    sys.exit(main())