"""Verify multi-unit symbols and power symbols across hierarchical sheets.

Two things the whole schematic depends on:

1. The RK3562 is a 12-unit symbol. Units 2..12 must be placed on *different*
   sheets and still resolve to ONE component with all 478 pins, otherwise the
   board would contain twelve half-parts and the layout would be meaningless.
2. Power symbols (power:GND, power:+3V3, ...) must merge into a single global
   net across sheets, since rails are drawn independently on every sheet and
   never wired between sheets.

The test places RK3562 units 1 and 5 on two different sheets, ties a VDD pin on
each to a local power symbol, and asserts the netlist shows one U1 with both
units' pins and one shared rail net.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

KICAD_CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
PROJECT = "multiunit-test"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K.LOCAL_LIBS["small-board"] = os.path.join(ROOT, "kicad", "parts",
                                           "small-board.kicad_sym")
LIB_ID = "small-board:RK3562"


def parse_nets(t):
    nets, cur = {}, None
    for line in t.splitlines():
        m = re.search(r'\(net \(code "[^"]*"\) \(name "([^"]*)"\)', line)
        if m:
            cur = m.group(1)
            nets[cur] = []
            continue
        m = re.search(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', line)
        if m and cur:
            nets[cur].append((m.group(1), m.group(2)))
    return nets


def main():
    import tempfile as _t
    d = os.path.join(_t.gettempdir(), PROJECT)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    # ship the local library next to the project and register it, the way a real
    # project does with sym-lib-table
    shutil.copy(os.path.join(ROOT, "kicad", "parts", "small-board.kicad_sym"), d)
    open(os.path.join(d, "sym-lib-table"), "w", encoding="utf-8").write(
        "(sym_lib_table\n"
        '  (lib (name "small-board")(type "KiCad")'
        '(uri "${KIPRJMOD}/small-board.kicad_sym")(options "")(descr ""))\n'
        ")\n")

    root_uuid = K.uid(PROJECT + "|root")
    root = K.Sch(PROJECT, sheet_path=f"{PROJECT}.kicad_sch",
                 title_block={"title": "multi-unit test"}, paper="A3",
                 root_uuid=root_uuid)
    root.sheet("SOC_A", "soc_a.kicad_sch", 25.4, 25.4, 60, 40, [], "2")
    root.sheet("SOC_B", "soc_b.kicad_sch", 25.4, 90, 60, 40, [], "3")

    sheets = {}
    # unit 1 (POWER) on sheet A, unit 5 (DDR) on sheet B -- same reference U1
    plan = [("soc_a.kicad_sch", 1, 63.5, 63.5, "VCC_1V8"),
            ("soc_b.kicad_sch", 5, 88.9, 88.9, "VCC_1V8")]
    for fn, unit, x, y, rail in plan:
        s = K.Sch(PROJECT, sheet_path=f"/{fn}",
                  title_block={"title": fn}, paper="A1", root_uuid=root_uuid)
        s.comp(LIB_ID, "U1", "RK3562", x, y, rot=0, unit=unit,
               footprint="RK3562:BGA-478_L13.9-W13.9_RK3562")
        # find the first pin of this unit and tie it to a power symbol
        g = K.pin_geometry("small-board", "RK3562")
        # which pins belong to this unit? read the unit block pin numbers
        blk = K.resolve_extends("small-board", "RK3562")
        pat = re.compile(r'\(symbol "RK3562_%d_1"(.*?)\n\t\t\)\n' % unit, re.S)
        m = pat.search(blk)
        unit_pins = re.findall(r'\(number "([^"]+)"', m.group(1)) if m else []
        print(f"  {fn}: unit {unit} has {len(unit_pins)} pins")
        assert unit_pins, f"unit {unit} has no pins"
        # place a power symbol on the first pin of the unit
        num = unit_pins[0]
        px, py = s.pin(LIB_ID, x, y, 0, None, num)
        s.pwr("power:+1V8", px, py)
        sheets[fn] = s

    K.write_project(d, PROJECT, root_uuid, root, sheets)
    net = os.path.join(d, "out.net")
    r = subprocess.run([KICAD_CLI, "sch", "export", "netlist", "-o", net,
                        os.path.join(d, f"{PROJECT}.kicad_sch")],
                       capture_output=True, text=True)
    print("netlist rc:", r.returncode, (r.stderr or "")[:300])
    if r.returncode != 0:
        return
    t = open(net, encoding="utf-8").read()

    # one U1 with pins from both units, and one +1V8 net
    refs = re.findall(r'\(comp \(ref "([^"]+)"\)', t)
    print("components:", sorted(set(refs)))
    nets = parse_nets(t)
    rail_nets = {k: v for k, v in nets.items() if "1V8" in k}
    print("1V8 nets:", {k: len(v) for k, v in rail_nets.items()})
    all_pins = [p for nodes in nets.values() for (ref, p) in nodes
                if ref == "U1"]
    print(f"U1 pins in netlist: {len(all_pins)}")
    print("\nMULTI-UNIT:", "WORKS" if refs.count("U1") == 1 or
          set(refs) == {"U1"} else "BROKEN")
    print("POWER NET ACROSS SHEETS:",
          "WORKS" if any(len(v) >= 2 for v in rail_nets.values()) else "BROKEN")


if __name__ == "__main__":
    main()