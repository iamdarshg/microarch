"""Project-level checks: EXP_GPIO/PCIE join across sheets; U1 unit-10 double place."""
import re
import sys
import collections

sys.path.insert(0, 'research/io')
from _scratch_nl import parse

nets = parse(sys.argv[1])
print("total nets:", len(nets))

WANT = sys.argv[2:] or ["EXP_GPIO_A0", "EXP_GPIO_B7", "PCIE_TXP", "PCIE_PERST_N",
                        "PCIE_WAKE_N", "USB_OTG_ID", "VBUS_HOST", "USB_CC1",
                        "CHG_OTG_EN", "EXP_3V3", "PCIE_3V3", "SOC_USB_DP"]
for w in WANT:
    hits = [(n, v) for n, v in nets.items() if n.rsplit("/", 1)[-1] == w]
    if not hits:
        print("\n%-16s ABSENT" % w)
        continue
    for n, v in hits:
        print("\n%-16s [%s] %d nodes:" % (w, n, len(v)))
        for ref, pin in v:
            print("    %-8s %s" % (ref, pin))

# duplicate ref+unit detection: same ref appearing on >1 sheet path
print("\nREFS APPEARING ON MULTIPLE SHEET PATHS:")
refsheets = collections.defaultdict(set)
for n, nodes in nets.items():
    for ref, pin in nodes:
        refsheets[ref].add(n)
# U1 is on many sheets by design; report U1 pins grouped
u1 = set()
for n, nodes in nets.items():
    for ref, pin in nodes:
        if ref == "U1":
            u1.add(pin)
print("  U1 distinct pins in project netlist:", len(u1))
print("  U1 has 1M2:", "1M2" in u1, " L2:", "L2" in u1)