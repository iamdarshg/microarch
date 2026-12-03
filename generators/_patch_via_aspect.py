"""Separate the THROUGH via from the MICRO via in the net class table.

THE DEFECT

`generators/rules.py` declared, for six of eight classes, `via_diameter 0.20 /
via_drill 0.10`. In KiCad those two fields are the **through** via that spans the
whole board; the outer-layer laser via is the separate `microvia_diameter` /
`microvia_drill` pair. So the board was telling every tool that its through-hole
drill is 0.100 mm.

On this 1.60 mm stack that is 16:1 aspect ratio. Standard mechanical capability
is 8:1; the cited ceiling is 16:1 (JLCPCB HDI FAQ Q6), and a laser microvia
fabricator plates a 0.100 mm through hole on 1.60 mm.**

AND I HAD ALREADY READ THE SYMPTOM AS A ROUTER DEFECT

copperline produced 1335 vias, every one `F.Cu..B.Cu 0.100 mm drill, 0.200 mm
width`. I recorded that as "the router chose an unbuildable via". It did not: the
DSN it was handed contained

    (via "Via[0-7]_200:100_um" "Via[0-7]_450:200_um" "Via[0-7]_250:120_um" ...)

and `Via[0-7]_200:100_um` is `ExportSpecctraDSN` faithfully exporting the 0.20 /
0.10 net class across all eight layers. The router used what it was given. The
table was wrong, not the router.

WHAT CHANGES

1. Every class's through via becomes 0.45 / 0.20 mm: 8:1 aspect on 1.60 mm, and
   a 0.125 mm annular ring, which is the standard capability number. Power was
   already 0.45 / 0.20 and is unchanged.

2. A new `MICROVIA` table carries the 0.20 / 0.10 mm laser pair per class. That
   is the geometry the 0.5 mm-pitch BGA escape needs, and it is correct there
   because it is one dielectric deep (0.10 mm outer prepreg), not 1.60 mm.

3. The board-wide `m_MinThroughDrill` floor rises from 0.10 to 0.20 mm, so a
   future edit cannot quietly reintroduce a through hole nothing can drill.

WHY A SEPARATE TABLE RATHER THAN A WIDER TUPLE

`CLASSES` is unpacked as a 6-tuple in five places (`rules.py`, `apply_rules.py`,
`pcb_api.py`, `rebuild_netclasses.py`, `netclasses_to_pro.py`). Widening it
would either break all five or need all five edited in the same commit, and the
two extra fields have exactly one consumer. A dict keyed by class name is the
smaller change and cannot be mis-unpacked.
"""
import io
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(HERE, "rules.py")

OLD_TABLE = '''CLASSES = [
    # 0.089, not 0.090: the process floor IS 0.09 mm (PCBWay min 3.5 mil) and the
    # copper on this board sits at exactly 0.0900, but KiCad compares floats and
    # flags `clearance 0.09 mm; actual 0.09 mm` as a violation - 56 of them on
    # this board, every one at equality. The 1 um allowance stops the equality
    # case being reported while still refusing anything actually below 0.089, so
    # the real constraint is unchanged and the report stops lying about it.
    ("Default", 0.089, 0.10, 0.20, 0.10,
     "0.10 mm signal, 0.09 mm min gap after etch; BGA escape"),
    ("Fine", 0.08, 0.10, 0.20, 0.10,
     "inside the 0.5 mm BGA field: 0.26 mm pad gap, one 0.10 track"),
    ("Power", 0.089, 0.30, 0.45, 0.20,
     "rails carry up to 2.5 A; 0.30 mm on outer, plane on inner"),
    ("DDR", 0.089, 0.10, 0.20, 0.10,
     "32-bit DDR3L-1600: 0.10 track at 1.35 V, matched within byte lane"),
    ("MIPI", 0.10, 0.12, 0.25, 0.12,
     "DSI/CSI differential pairs, 100 ohm"),
    ("USB", 0.089, 0.20, 0.30, 0.15,
     "USB2 HS 90 ohm pair: floor clearance, controlled width, matched length"),
    ("RF50", 0.15, 0.30, 0.30, 0.15,
     "2.4/5 GHz antenna feed, 50 ohm coplanar on F.Cu"),
    ("RF900", 0.15, 0.30, 0.30, 0.15,
     "868/915 MHz feed, 50 ohm, wider trace than at 2.4 GHz"),
]'''

NEW_TABLE = '''# A THROUGH VIA AND A MICRO VIA ARE DIFFERENT PROCESSES AND THE TABLE HAD THEM MIXED.
#
# The two middle numbers are the THROUGH via: it spans F.Cu to B.Cu, so its
# drill has to be plated through 1.60 mm of board. Standard capability is 8:1
# aspect (cited ceiling 16:1, see fab_rules.py), so 1.60 / 0.20 = 8.0:1 and
# anything under ~0.16 mm cannot be quoted at all.
#
# This table used to say 0.20 / 0.10 for six of eight classes, i.e. a 16:1
# through hole. Every tool took it at face value: ExportSpecctraDSN wrote
# `Via[0-7]_200:100_um`, and copperline then produced 1335 vias that were all
# 0.100 mm drill straight through the board. I first logged that as a router
# defect. The router used exactly what it was given.
#
# The 0.20 / 0.10 pair is the right geometry for the BGA escape, but as a LASER
# microvia - one 0.10 mm dielectric deep, not 1.60 mm - so it now lives in
# MICROVIA below where KiCad reads it as the microvia pair.
CLASSES = [
    # 0.089, not 0.090: the process floor IS 0.09 mm (PCBWay min 3.5 mil) and the
    # copper on this board sits at exactly 0.0900, but KiCad compares floats and
    # flags `clearance 0.09 mm; actual 0.09 mm` as a violation - 56 of them on
    # this board, every one at equality. The 1 um allowance stops the equality
    # case being reported while still refusing anything actually below 0.089, so
    # the real constraint is unchanged and the report stops lying about it.
    #
    # via 0.45/0.20 is 8:1 on 1.60 mm with a 0.125 mm ring: the standard
    # mechanical number, and the one the fabricator will actually quote.
    ("Default", 0.089, 0.10, 0.45, 0.20,
     "0.10 mm signal, 0.09 mm min gap after etch; BGA escape"),
    ("Fine", 0.08, 0.10, 0.45, 0.20,
     "inside the 0.5 mm BGA field: 0.26 mm pad gap, one 0.10 track"),
    ("Power", 0.089, 0.30, 0.45, 0.20,
     "rails carry up to 2.5 A; 0.30 mm on outer, plane on inner"),
    ("DDR", 0.089, 0.10, 0.45, 0.20,
     "32-bit DDR3L-1600: 0.10 track at 1.35 V, matched within byte lane"),
    ("MIPI", 0.10, 0.12, 0.45, 0.20,
     "DSI/CSI differential pairs, 100 ohm"),
    ("USB", 0.089, 0.20, 0.45, 0.20,
     "USB2 HS 90 ohm pair: floor clearance, controlled width, matched length"),
    ("RF50", 0.15, 0.30, 0.45, 0.20,
     "2.4/5 GHz antenna feed, 50 ohm coplanar on F.Cu"),
    ("RF900", 0.15, 0.30, 0.45, 0.20,
     "868/915 MHz feed, 50 ohm, wider trace than at 2.4 GHz"),
]

# The laser via, one dielectric deep. KiCad's `microvia_diameter` /
# `microvia_drill` pair; 0.10 mm drill is correct HERE because the depth is the
# 0.10 mm outer prepreg, i.e. 1:1, not the 16:1 it was when written as a
# through via.
#
# This is what makes a 0.5 mm-pitch BGA escapable: the pads leave a 0.26 mm gap,
# a via needs diameter + 2 x clearance, so 0.20 + 2 x 0.08 = 0.36 mm does not fit
# between pads -- but it does fit INSIDE a pad (via-in-pad), which is how every
# 0.5 mm-pitch device on this board escapes.
MICROVIA = {
    "Default": (0.20, 0.10),
    "Fine": (0.20, 0.10),
    "Power": (0.20, 0.10),
    "DDR": (0.20, 0.10),
    "MIPI": (0.20, 0.10),
    "USB": (0.20, 0.10),
    "RF50": (0.20, 0.10),
    "RF900": (0.20, 0.10),
}

# Minimum drill a mechanical drill may be asked for on this stack. 0.20 mm keeps
# a through via at 8:1; the floor used to read 0.10, which is a laser number
# applied to a mechanical process.
MIN_THROUGH_DRILL = 0.20'''

OLD_DRILL = '    ds.m_MinThroughDrill = pcbnew.FromMM(0.10)'
NEW_DRILL = ('    # 0.20, not 0.10: a through via must be plated through 1.60 mm, so a\n'
             '    # 0.10 mm floor licenses a 16:1 hole no fabricator will make.\n'
             '    ds.m_MinThroughDrill = pcbnew.FromMM(MIN_THROUGH_DRILL)\n'
             '    ds.m_MicroViasMinSize = pcbnew.FromMM(0.20)\n'
             '    ds.m_MicroViasMinDrill = pcbnew.FromMM(0.10)')

OLD_LOOP = '''        c.SetClearance(pcbnew.FromMM(clr))
        c.SetTrackWidth(pcbnew.FromMM(trk))
        c.SetViaDiameter(pcbnew.FromMM(via))
        c.SetViaDrill(pcbnew.FromMM(drill))
        ns.SetNetclass(name, c)
        made[name] = c'''

NEW_LOOP = '''        c.SetClearance(pcbnew.FromMM(clr))
        c.SetTrackWidth(pcbnew.FromMM(trk))
        c.SetViaDiameter(pcbnew.FromMM(via))
        c.SetViaDrill(pcbnew.FromMM(drill))
        # The laser pair, which is a DIFFERENT process from the through via
        # above. `u` is KiCad's micro-via field prefix.
        if name in MICROVIA:
            mdia, mdrill = MICROVIA[name]
            c.SetuViaDiameter(pcbnew.FromMM(mdia))
            c.SetuViaDrill(pcbnew.FromMM(mdrill))
        ns.SetNetclass(name, c)
        made[name] = c'''

OLD_REPORT = '''        print("  %-8s clearance %.3f track %.3f via %.2f/%.2f"
              % (name, pcbnew.ToMM(c.GetClearance()),
                 pcbnew.ToMM(c.GetTrackWidth()),
                 pcbnew.ToMM(c.GetViaDiameter()),
                 pcbnew.ToMM(c.GetViaDrill())))'''
NEW_REPORT = '''        print("  %-8s clearance %.3f track %.3f via %.2f/%.2f uvia %.2f/%.2f"
              % (name, pcbnew.ToMM(c.GetClearance()),
                 pcbnew.ToMM(c.GetTrackWidth()),
                 pcbnew.ToMM(c.GetViaDiameter()),
                 pcbnew.ToMM(c.GetViaDrill()),
                 pcbnew.ToMM(c.GetuViaDiameter()),
                 pcbnew.ToMM(c.GetuViaDrill())))'''


def splice(text, old, new, what):
    n = text.count(old)
    if n != 1:
        raise SystemExit("FAIL: anchor for %s matched %d times, expected 1. "
                         "Refusing to write a half-applied patch." % (what, n))
    return text.replace(old, new)


def main():
    src = io.open(RULES, encoding="utf-8").read()
    for old, new, what in ((OLD_TABLE, NEW_TABLE, "CLASSES table"),
                           (OLD_DRILL, NEW_DRILL, "min through drill"),
                           (OLD_LOOP, NEW_LOOP, "netclass loop"),
                           (OLD_REPORT, NEW_REPORT, "report line")):
        src = splice(src, old, new, what)
    io.open(RULES, "w", encoding="utf-8", newline="\n").write(src)
    print("patched %s" % RULES)
    print("  through vias  -> 0.45 / 0.20 mm  (8:1 on 1.60 mm)")
    print("  micro vias    -> 0.20 / 0.10 mm  (1:1 over 0.10 mm prepreg)")
    print("  min through drill -> %.2f mm" % 0.20)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())