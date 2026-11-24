"""Report single-node nets on a sheet: a net with one pin is a dangling wire.

Rationale: KiCad's ERC flags `label_dangling` so noisily (see block b14: it
fires on every short stub) that real orphans hide in the count. A net with
exactly ONE node is unambiguously an orphan regardless of labels.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import read_netlist as R  # noqa: E402

# Nets that legitimately terminate in one place on a given sheet because the
# other end lives on another sheet (global labels) are still 1 node HERE, so
# they are expected; only report nets that are not obviously cross-sheet.
EXPECT_CROSS = ("VCC", "VDD", "GND", "VBUS", "VSYS", "VBAT", "VTT", "AVDD",
                "VCCA", "VDDA", "VREF", "+3V3", "+5V", "+1V8")

# Cross-sheet SIGNAL nets: they leave this sheet through a global label and are
# consumed elsewhere (SoC GPIO, charger, connector). Listing them explicitly is
# the point -- if a name here stops appearing on this sheet, the sheet lost a
# connection and this list is the reminder to look. Keep it in sync with
# docs/schematic-architecture.md rather than growing it silently.
XSIG = {
    "PMIC_SCL", "PMIC_SDA", "PMIC_INT", "PMIC_CLK32K", "PMIC_PWRON",
    "PMIC_SLEEP", "SYS_RESET_N", "PMIC_VDC", "PMIC_BATDIV",
    "PMIC_SNSP", "PMIC_SNSN",
}


def is_cross(net):
    leaf = net.lstrip("/")
    return leaf.startswith(EXPECT_CROSS) or leaf in XSIG


def main(path):
    n = R.load(path)
    singles = [(k, v) for k, v in n.items() if len(v) == 1]
    cross = [k for k, _ in singles if is_cross(k)]
    local = [(k, v[0]) for k, v in singles if not is_cross(k)]
    print("nets %d, single-node %d (cross-sheet %d, local %d)"
          % (len(n), len(singles), len(cross), len(local)))
    for k, node in sorted(local):
        print("  ORPHAN %-28s %s" % (k, node))
    return local


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else
         os.path.join(os.environ["TEMP"], "s02.net"))