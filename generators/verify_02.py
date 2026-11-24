"""Verify sheet 02: VCC_DDR and GND must be separate nets."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import nets as N  # noqa: E402
import read_netlist as R  # noqa: E402

NET = os.path.join(os.environ["TEMP"], "s02.net")


def main(path=NET):
    n = R.load(path)
    print("nets: %d" % len(n))
    suspicious = []
    for name, nodes in n.items():
        if name in ("VCC_DDR", "GND", "VTT", "VCC_3V3", "DDR_VREF"):
            print("  %-10s %3d nodes" % (name, len(nodes)))
        # A power rail that swallowed a ground ball is the exact bug we fixed.
        if N.net_kind(name) == "rail":
            bad = [x for x in nodes if x[0].startswith("U20")]
            if len(bad) > 60:
                suspicious.append((name, len(bad)))
    print("rails with >60 DRAM nodes:", suspicious or "none")
    assert not suspicious, "a rail is still swallowing DRAM balls"

    gnd = set(n.get("GND", []))
    for ref in ("U201", "U202"):
        gnd_pins = {p for r, p in gnd if r == ref}
        assert len(gnd_pins) == 21, "%s GND pins %d != 21" % (ref, len(gnd_pins))
        vcc = {p for r, p in n.get("VCC_DDR", []) if r == ref}
        assert len(vcc) == 18, "%s VCC_DDR pins %d != 18" % (ref, len(vcc))
        assert not (gnd_pins & vcc), "%s: GND and VCC_DDR share pins" % ref
        print("OK %s: 21 GND + 18 VCC_DDR, disjoint" % ref)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else NET)
