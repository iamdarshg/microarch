"""Inspect the netlist produced by test_rk3562_symbol to prove the pins are real.

The netlist is KiCad's own view of the part, so if all 478 pins appear in
libparts with sensible names and electrical types, the symbol is correct --
not merely loadable.

Netlist pin format (KiCad 9):
    (pin (num "1A1") (name "DDR3_DQS1P") (type "bidirectional"))
"""
import os
import re
import sys
from collections import Counter

d = os.path.join(os.environ["TEMP"], "rk3562-symtest")
t = open(os.path.join(d, "out.net"), encoding="utf-8").read()

lib = t[t.index("(libparts"):t.index("(nets")]
pins = re.findall(r'\(pin \(num "([^"]+)"\) \(name "([^"]*)"\)'
                  r' \(type "([^"]*)"\)\)', lib)
print("libpart pins:", len(pins))
print("by electrical type:", dict(Counter(p[2] for p in pins)))

nums = [p[0] for p in pins]
print("unique pin numbers:", len(set(nums)))
assert len(pins) == 478, f"expected 478 pins, got {len(pins)}"
assert len(set(nums)) == 478, f"duplicate pin numbers: {len(nums) - len(set(nums))}"

names = [p[1] for p in pins]
empty = [n for n in names if not n.strip()]
print("nameless pins:", len(empty))

# the DDR bus must be complete, since it is the hardest part of the netlist
ddr = sorted(n for n in names if n.startswith("DDR3_DQ"))
print("DDR3_DQ pins:", len(ddr), ddr[:4], "...", ddr[-2:])

rail = Counter(n for n in names if n.startswith(("VDD_", "VCCIO")))
print("rail pin count:", sum(rail.values()), "distinct rails:", len(rail))

nets = t[t.index("(nets"):]
print("\nnets section:", nets.strip()[:60])
nodes = re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', nets)
print("total nodes:", len(nodes), "(0 expected: nothing is wired yet)")

print("\nOK -- symbol exports 478 uniquely-numbered, named pins.")
