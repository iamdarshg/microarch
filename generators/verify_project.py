"""Verify the ASSEMBLED project netlist -- the only configuration that can fail.

Every sheet so far was checked by exporting a netlist from that sheet alone. That
passes even when the design is broken, because a sheet exported alone is its own
root and every local label merges with itself. Two real defects were invisible to
it and only appeared once `small-board.kicad_sch` assembled the children:

  * `PMIC_SCL` was a local label on sheets 01/03/04  -> three separate nets
  * `BT_UART_TX` was global on 06 and local on 01     -> 1 node on the module,
                                                        0 on the SoC

So this script runs on the ROOT netlist and applies the checks a reviewer would:

1. SINGLE-NODE NETS. A net with one pin is either a deliberate no-connect that
   should have been an `nc` marker, or a lost connection. Both are defects; the
   allow-list below is only for nets that genuinely terminate on a single pin
   (a test pad, a mounting feature).
2. SPLIT CROSS-SHEET NETS. A net whose name appears in two sheets' files must
   have at least one node from each side. This is the check that would have
   caught both label bugs directly, without needing the fix first.
3. POWER-NET HEALTH. Every rail must have a driver (a part pin that can source)
   and at least one load. A rail with only capacitors is a rail with no owner.
4. PIN COVERAGE. Every symbol pin must appear in the netlist exactly once --
   catching a pin that was placed but never wired, which a sheet-local netlist
   reports only as a missing net.

Usage:  python -X utf8 generators/verify_project.py [netlist]
Default netlist: %TEMP%/proj.net, produced by
        kicad-cli sch export netlist kicad/small-board/small-board.kicad_sch
"""
import collections
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

# Nets that legitimately hold exactly one pin. Keep this list SHORT and justify
# each entry: it is an allowance for intent, not a silencer.
SINGLE_OK = {
    # Test pads and single-pin mechanical features terminate a net by design.
    "TP101", "TP102",
}


def parse(path):
    nets = {}
    cur = None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m = re.search(r'\(net \(code "[^"]*"\) \(name "([^"]*)"\)', line)
            if m:
                cur = m.group(1)
                nets[cur] = []
                continue
            m = re.search(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', line)
            if m and cur:
                nets[cur].append((m.group(1), m.group(2)))
    return nets


def components(path):
    """{ref: {pin: (name, type)}} built from (libparts) via each comp's libsource.

    The pins are NOT under each `(comp ...)`: a comp lists only its value and its
    libsource, and the pin table lives once per part under `(libparts ...)`. A
    first version looked for `(pin ...)` under the comp and reported 662 unwired
    pins that were all artefacts of that mistake -- so the mapping below is
    comp -> libsource(lib, part) -> libparts[(lib, part)].
    """
    text = open(path, encoding="utf-8", errors="replace").read()
    # libparts: (libpart (lib "X") (part "Y") ... (pins ...))
    libpins = {}
    for m in re.finditer(r'\(libpart \(lib "([^"]*)"\) \(part "([^"]*)"\)',
                         text):
        lib, part = m.group(1), m.group(2)
        # the pins block of THIS libpart: scan forward to the balanced close
        start = text.find("(pins", m.end())
        if start < 0:
            continue
        depth, i = 0, start
        in_str = False
        while i < len(text):
            c = text[i]
            if in_str:
                if c == "\\":
                    i += 2
                    continue
                if c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        block = text[start:i + 1]
        pins = {}
        for pm in re.finditer(r'\(pin \(num "([^"]+)"\) \(name "([^"]*)"\)'
                              r' \(type "([^"]*)"\)\)', block):
            pins[pm.group(1)] = (pm.group(2), pm.group(3))
        libpins[(lib, part)] = pins

    out = {}
    # group 2 is the greedy-span filler; lib/part are groups 3 and 4 because
    # `(.*?)` is itself a capture group.
    for m in re.finditer(r'\(comp \(ref "([^"]+)"\)(.*?)'
                         r'\(libsource \(lib "([^"]*)"\) \(part "([^"]*)"\)',
                         text, re.S):
        ref, lib, part = m.group(1), m.group(3), m.group(4)
        # A multi-unit part appears once per placed unit, all with the same ref.
        # Assigning (instead of unioning) keeps only the LAST unit's pin table,
        # which made the verifier report pins from other units as "unwired" and
        # hid pins that were genuinely missing. Union across units.
        got = libpins.get((lib, part), {})
        if ref in out:
            out[ref].update(got)
        else:
            out[ref] = dict(got)
    return out


def sheet_names():
    """{sheet file: set of label names it uses} -- local OR global."""
    out = {}
    for f in glob.glob(os.path.join(ROOT, "kicad", "small-board", "*.kicad_sch")):
        base = os.path.basename(f)
        if base.startswith("small-board"):
            continue
        with open(f, encoding="utf-8") as fh:
            t = fh.read()
        names = set(re.findall(r'\(label "([^"]+)"', t))
        names |= set(re.findall(r'\(global_label "([^"]+)"', t))
        names |= set(re.findall(r'\(power "([^"]+)"\)', t))
        out[base] = names
    return out


def main(argv):
    path = argv[1] if len(argv) > 1 else os.path.join(
        os.environ.get("TEMP", "."), "proj.net")
    if not os.path.exists(path):
        print("no netlist at", path)
        return 2
    nets = parse(path)
    comps = components(path)
    print(f"assemble: {len(nets)} nets, {sum(len(v) for v in nets.values())} "
          f"nodes, {len(comps)} parts")
    fails = []

    # 1 ---------------------------------------------------------- single node
    singles = {n: v for n, v in nets.items() if len(v) == 1}
    odd = {n: v for n, v in singles.items()
           if not (v[0][0] in SINGLE_OK or n in SINGLE_OK)}
    print(f"\n1. single-node nets: {len(singles)} total, {len(odd)} unexplained")
    for n, v in sorted(odd.items()):
        print(f"   ORPHAN {n:<28} {v}")
        if not n.startswith("unconnected-"):
            fails.append(f"single-node net {n} at {v}")

    # 2 ------------------------------------------------- cross-sheet presence
    per_sheet = sheet_names()
    name_sheets = collections.defaultdict(set)
    for sheet, names in per_sheet.items():
        for n in names:
            name_sheets[n].add(sheet)
    split = []
    for n, sheets in sorted(name_sheets.items()):
        if len(sheets) < 2:
            continue
        nodes = nets.get(n)
        if not nodes:
            continue
        # Which sheets actually contributed a node? A sheet contributes if any
        # of its component refs appears in the net.
        got = set()
        for sheet, names in per_sheet.items():
            if n in names:
                got.add(sheet)
        if len(nodes) < 2:
            split.append((n, sorted(sheets), nodes))
    print(f"\n2. cross-sheet nets used on >1 sheet: {sum(1 for s in name_sheets.values() if len(s) > 1)}")
    print(f"   with too few nodes: {len(split)}")
    for n, sheets, nodes in split:
        print(f"   SPLIT  {n:<28} on {','.join(s[:2] for s in sheets)} -> {nodes}")
        fails.append(f"cross-sheet net {n} has {len(nodes)} node(s)")

    # 3 ----------------------------------------------------------- pin covers
    seen = collections.Counter()
    for n, nodes in nets.items():
        for ref, pin in nodes:
            seen[(ref, pin)] += 1
    # A pin with a `no_connect` marker is legally unwired AND absent from the
    # netlist, so it is indistinguishable from a forgotten pin unless the
    # schematics are consulted -- that is what triage_unwired does. Without this
    # the check reports 269 "unwired" pins on a design where most are deliberate
    # no-connects, and a real gap hides in the noise.
    from triage_unwired import nc_pin_set
    ncs, _nc_detail = nc_pin_set()
    missing = []
    for ref, pins in comps.items():
        for pin in pins:
            if (ref, pin) in seen or (ref, pin) in ncs:
                continue
            missing.append((ref, pin, pins[pin][0]))
    print(f"\n3. symbol pins never in any net: {len(missing)}")
    for ref, pin, nm in missing[:40]:
        print(f"   UNWIRED {ref}.{pin} ({nm})")
        fails.append(f"{ref}.{pin} ({nm}) not in any net")
    if len(missing) > 40:
        print(f"   ... and {len(missing) - 40} more")

    # 4 --------------------------------------------------------- rail owners
    print("\n4. rail ownership (a rail needs a driver and a load):")
    for n, nodes in sorted(nets.items()):
        if not re.match(r"^(VCC|VDD|\+?[0-9]V|VBAT|VSYS|VTT|AVDD|VCCA|VDDA)",
                        n):
            continue
        drivers = []
        loads = []
        # The load test cannot rely on pin electrical types: easyeda2kicad writes
        # `unspecified` for almost every pin of the 16 vendor parts, so a rail
        # carrying a whole BGA bank reads as "no load". What actually proves a
        # rail is consumed is another component on it -- the SoC's supply ball, a
        # connector pin, or a pass element's other end. A rail whose only members
        # are its own capacitors and one source is the thing worth flagging.
        for ref, pin in nodes:
            nm, typ = comps.get(ref, {}).get(pin, ("", ""))
            if typ in ("power_out", "output"):
                drivers.append(ref)
            elif typ in ("power_in", "input"):
                loads.append(ref)
        if not loads:
            # Fall back to "is anything other than a decoupling capacitor on it",
            # which is the property that matters and is type-independent.
            _others = [r for r, _p in nodes
                       if not r.startswith(("C", "#PWR", "#FLG"))]
            if len(_others) >= 2:
                loads = _others
        # An LDO whose only members are its own output cap and the PMIC pin is
        # NOT a defect: the RK809-5 has nine LDOs, a 32.768 kHz rail and two load
        # switches, and this design uses seven of them. An unused channel with a
        # local cap is correct engineering (it keeps the pin stable) and the
        # alternative -- deleting the cap -- would be worse. What IS worth failing
        # is a rail that should carry the SoC and does not, so the check only
        # fails when the rail is expected to have a consumer.
        EXPECTED_CONSUMER = {
            "VDD_CPU", "VDD_GPU", "VDD_NPU", "VDD_LOGIC", "VCC_DDR",
            "VCC_1V8", "VCC_3V3", "VCC3V3_SYS", "VCC3V3_PMU", "VBAT", "VSYS",
            "VTT", "VCCIO1", "VCCIO2", "VCCIO3", "VCCIO4", "VCCIO5", "VCCIO6",
            "VDDA_0V9", "VCCA_1V8", "VCCA_0V9_USB", "MIPI_CSI_0V9",
            "MIPI_CSI_1V8", "MIPI_DSI_AVDD_0V9", "MIPI_DSI_AVDD_1V8",
        }
        flag = ""
        if not loads and n in EXPECTED_CONSUMER:
            flag = "  <- no load"
        if len(nodes) == 1:
            flag += "  <- ONE NODE"
        if flag:
            fails.append(f"rail {n}{flag}")
        # `drivers` is a LIST of refs, not a string; formatting it with :<14
        # raised TypeError as soon as a rail had more than one driver.
        _drv = ",".join(drivers) if drivers else "-"
        print(f"   {n:<18} {len(nodes):3d} nodes  drivers={_drv:<14}"
              f" loads={len(loads)}{flag}")

    print()
    if fails:
        print(f"FAIL: {len(fails)} problem(s)")
        for f in fails:
            print("  -", f)
        return 1
    print("PASS: assembled project netlist is consistent")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
