"""Confirm which candidate SoC balls the assembled project netlist leaves free.

free_gpios.py works from the ball map, which does not know what the schematic
connected. This reads the netlist the same way find_orphans.py does (line-wise,
because the (net ...) blocks nest) and prints the net attached to each ball.
"""
import re
import sys

NET = sys.argv[1] if len(sys.argv) > 1 else r"work/root.net"
CAND = sys.argv[2].split(",") if len(sys.argv) > 2 else [
    "AF22", "AE22", "1R13", "AF23", "AE24", "K2", "J2", "H2", "H3", "D1",
    "G3", "G2", "P27", "AB3", "AB2", "N1", "P3", "P2", "R3", "R1",
]

text = open(NET, encoding="utf-8", errors="ignore").read()
lines = text.split("\n")

cur = None
member = {}
for line in lines:
    s = line.strip()
    m = re.match(r'\(net \(code "[^"]*"\) \(name "([^"]*)"\)', s)
    if m:
        cur = m.group(1)
        continue
    m = re.match(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', s)
    if m and m.group(1) == "U1":
        member[m.group(2)] = cur

for ball in CAND:
    print("%-5s %s" % (ball, member.get(ball, "<NOT IN NETLIST>")))
