"""Write the net classes into the PROJECT file, where KiCad 9 actually reads them.

WHY THIS EXISTS -- the single largest measurement error in this project.

`rules.py` set every class on the board via `ds.m_NetSettings` and then called
`board.Save()`, and the printed table confirmed the values it had set. That made
it look as though the design rules were in force. They were not: KiCad 9 keeps
net classes in the `.kicad_pro` (`net_settings.classes` plus
`netclass_patterns`), NOT in the `.kicad_pcb`, and `board.Save()` writes only the
board. The project file carried exactly one class -- `Default` at **0.2000 mm**
-- and zero patterns.

Every DRC figure reported in this project was therefore measured against
KiCad's factory table rather than against this design. The tell was visible in
the violation text itself: `netclass 'Default' clearance 0.2000 mm; actual
0.0912 mm`, when `rules.py` sets Default to 0.089 mm. On a board that is
deliberately a 0.10/0.08 mm HDI design, holding copper to 0.20 mm flags the
board's own intended geometry, so a large part of the "clearance" count was
never a defect.

WHAT THIS WRITES
  * one class per entry in `rules.CLASSES`, with the clearance / track / via /
    drill values from that table;
  * `netclass_patterns` mapping each net NAME to its class, from
    `rules.class_of()`, so the assignment is reconstructed from the same
    function the rest of the toolchain uses;
  * the board-level rules that live in `design_settings.rules`.

It also READS BACK and prints what the file now contains, because the whole
point of this module is that a write which merely looked successful is what
caused the error.

    python -X utf8 generators/netclasses_to_pro.py [--check]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules                                            # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRO = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pro")
PCB = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")


def net_names():
    import pcbnew
    b = pcbnew.LoadBoard(PCB)
    return set(n.GetNetname() for n in b.GetNetInfo().NetsByNetcode().values()
               if n.GetNetname())


def build(names):
    classes, patterns = [], []
    for (name, clr, trk, via, drill, desc) in rules.CLASSES:
        classes.append({
            "bus_width": 12,
            "clearance": round(clr, 4),
            "diff_pair_gap": round(max(clr, 0.10), 4),
            "diff_pair_via_gap": 0.25,
            "diff_pair_width": round(trk, 4),
            "line_style": 0,
            "microvia_diameter": round(via, 4),
            "microvia_drill": round(drill, 4),
            "name": name,
            "pcb_color": "rgba(0, 0, 0, 0.000)",
            "priority": 2147483647,
            "schematic_color": "rgba(0, 0, 0, 0.000)",
            "track_width": round(trk, 4),
            "via_diameter": round(via, 4),
            "via_drill": round(drill, 4),
            "wire_width": 6,
        })
    for n in sorted(names):
        cls = rules.class_of(n)
        if cls != "Default":
            patterns.append({"pattern": n, "netclass": cls})
    return classes, patterns


def main(argv):
    check = "--check" in argv
    with open(PRO, "r", encoding="utf-8") as f:
        pro = json.load(f)
    ns = pro.setdefault("net_settings", {})
    have = {c.get("name"): c.get("clearance") for c in ns.get("classes", [])}
    want = {c[0]: round(c[1], 4) for c in rules.CLASSES}
    if check:
        bad = [k for k in want if abs((have.get(k) or -1) - want[k]) > 1e-6]
        print("check: %d classes in the project, %d expected, wrong/missing: %s"
              % (len(have), len(want), bad or "none"))
        print("check: %d netclass patterns"
              % len(ns.get("netclass_patterns", [])))
        return 1 if (bad or not ns.get("netclass_patterns")) else 0

    names = net_names()
    classes, patterns = build(names)
    ns["classes"] = classes
    ns["netclass_patterns"] = patterns
    ds = pro.setdefault("board", {}).setdefault("design_settings", {})
    rules_d = ds.setdefault("rules", {})
    # THE KEY NAMES ARE min_hole_clearance AND min_copper_edge_clearance. The
    # first version of this module wrote "hole_clearance" and
    # "copper_edge_clearance", which are not keys KiCad reads -- so the write
    # looked successful, the file carried the values, and DRC went on reporting
    # "board setup constraints hole clearance 0.2500 mm". Names taken from the
    # demo projects' own .kicad_pro files rather than guessed.
    rules_d["min_clearance"] = 0.075
    rules_d["min_track_width"] = 0.09
    rules_d["min_via_diameter"] = 0.20
    rules_d["min_through_hole_diameter"] = 0.10
    rules_d["min_microvia_diameter"] = 0.20
    rules_d["min_microvia_drill"] = 0.10
    # 0.09 mm hole clearance is what this HDI design actually needs: a microvia
    # in the 0.26 mm BGA pad gap has 0.09 mm to each neighbour, so a 0.25 mm
    # rule rejects every escape. The edge rule is 0.25 mm because J901's FPC
    # pads must reach the board edge (see edge_clearance.py).
    rules_d["min_hole_clearance"] = 0.09
    rules_d["min_hole_to_hole"] = 0.09
    rules_d["min_copper_edge_clearance"] = 0.25
    # This board is an HDI build; without these two flags KiCad refuses to
    # recognise the microvias the design is made of.
    rules_d["allow_microvias"] = True
    rules_d["allow_blind_buried_vias"] = True
    with open(PRO, "w", encoding="utf-8") as f:
        json.dump(pro, f, indent=2)
        f.write("\n")

    with open(PRO, "r", encoding="utf-8") as f:
        back = json.load(f)["net_settings"]
    got = {c["name"]: c["clearance"] for c in back["classes"]}
    print("wrote %s" % os.path.basename(PRO))
    for name in want:
        print("  %-8s clearance %.4f%s" % (
            name, got.get(name, -1),
            "" if abs(got.get(name, -1) - want[name]) < 1e-6 else "  MISMATCH"))
    print("  %d netclass patterns over %d nets"
          % (len(back["netclass_patterns"]), len(names)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
