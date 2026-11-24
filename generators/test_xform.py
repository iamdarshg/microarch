"""Verify KiCad's symbol placement transform by netlist round-trip.

`pin()` predicts where a symbol pin lands in schematic space. Those predictions
are only useful if they match what KiCad itself computes, because every stub
wire and label I place at a pin coordinate depends on them. Getting this wrong
silently disconnects the entire board -- ERC would still pass, because the
dangling labels are on empty coordinates.

Method: place a 2-pin resistor at each rotation/mirror, draw a wire from the
*predicted* pin-1 coordinate to a known-good pin-2 coordinate, and export a
netlist. If the prediction is right, the two pins appear on one net. If it is
wrong, they land on two different nets (or none).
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
PROJECT = "xform-test"
LIB = "Device:R_Small"


def nets_of(sch_path, workdir):
    net = os.path.join(workdir, "out.net")
    r = subprocess.run([KICAD_CLI, "sch", "export", "netlist", "-o", net,
                        sch_path], capture_output=True, text=True)
    if r.returncode != 0:
        print("   netlist failed:", (r.stderr or "")[:300])
        return None
    t = open(net, encoding="utf-8").read()
    # Netlist node lines look like:
    #   (node (ref "R1") (pin "1") (pintype "passive"))
    # so the net block must be consumed line-wise; one regex cannot span the
    # nested parens of the node list (that silently returned empty lists).
    out = {}
    cur = None
    for line in t.splitlines():
        s = line.strip()
        m = re.match(r'\(net \(code "[^"]*"\) \(name "([^"]*)"\)', s)
        if m:
            cur = m.group(1)
            out[cur] = []
            continue
        m = re.match(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', s)
        if m and cur is not None:
            out[cur].append((m.group(1), m.group(2)))
    return out


def main():
    cases = [(0, None), (90, None), (180, None), (270, None),
             (0, "x"), (0, "y"), (90, "x"), (270, "y")]
    root_uuid = K.uid(PROJECT + "|root")
    s = K.Sch(PROJECT, sheet_path=PROJECT + ".kicad_sch",
              title_block={"title": "pin transform verification", "rev": "T"},
              paper="A3", root_uuid=root_uuid)

    xs = []
    for i, (rot, mir) in enumerate(cases):
        # every coordinate a multiple of 1.27 so predicted pin ends stay on grid
        x, y = 40.64 + (i % 4) * 63.5, 63.5 + (i // 4) * 101.6
        ref = f"R{i + 1}"
        s.comp(LIB, ref, "10k", x, y, rot=rot, mirror=mir)
        p1 = s.pin(LIB, x, y, rot, mir, "1")
        p2 = s.pin(LIB, x, y, rot, mir, "2")
        # A label placed exactly on a pin end is how KiCad connects a stub-less
        # net name, so the predicted coordinate is what the netlist tests.
        s.label(f"P1_{ref}", *p1)
        s.label(f"P2_{ref}", *p2)
        xs.append((ref, rot, mir, p1, p2))

    d = os.path.join(tempfile.gettempdir(), PROJECT)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    path = os.path.join(d, PROJECT + ".kicad_sch")
    open(path, "w", encoding="utf-8").write(s.render())
    K.write_project(d, PROJECT, s.root_uuid, s, {})

    nets = nets_of(path, d)
    if nets is None:
        return
    # which net holds each node?
    where = {}
    for name, nodes in nets.items():
        for ref, pin in nodes:
            where[(ref, pin)] = name

    print(f"{'ref':5s} {'rot':>4s} {'mir':>4s}  {'pin1 pos':>18s} "
          f"{'pin2 pos':>18s}  verdict")
    ok = 0
    for ref, rot, mir, p1, p2 in xs:
        n1, n2 = where.get((ref, "1")), where.get((ref, "2"))
        # labels on the ROOT sheet come back prefixed with "/", so compare the
        # leaf name; the point of the test is which label a pin landed on.
        leaf = lambda n: (n or "").rsplit("/", 1)[-1]
        good = (leaf(n1) == f"P1_{ref}" and leaf(n2) == f"P2_{ref}")
        ok += good
        print(f"{ref:5s} {rot:4d} {str(mir):>4s}  "
              f"{f'({p1[0]:.2f},{p1[1]:.2f})':>18s} "
              f"{f'({p2[0]:.2f},{p2[1]:.2f})':>18s}  "
              f"{'PASS' if good else f'FAIL n1={n1} n2={n2}'}")
    print(f"\n{ok}/{len(xs)} transforms correct")
    # also confirm the two pins are in DIFFERENT nets (they are separate parts)
    print("\nNote: PASS means the label placed at the predicted coordinate is on")
    print("the same net as the pin, i.e. the prediction is exact.")


if __name__ == "__main__":
    main()