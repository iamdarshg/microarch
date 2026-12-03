"""Print every node on one net, from a kicadsexpr netlist.

Written as a file because inline python carrying regex literals in PowerShell
keeps dying on quote handling - the same failure has now cost three attempts.
"""
import re
import sys

net_path = sys.argv[1]
want = sys.argv[2]

text = open(net_path, encoding="utf-8", errors="ignore").read()
cur = None
rows = []
for line in text.split("\n"):
    s = line.strip()
    m = re.match(r'\(net \(code "[^"]*"\) \(name "([^"]*)"\)', s)
    if m:
        cur = m.group(1)
        continue
    m = re.match(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', s)
    if m and cur and want in cur:
        rows.append((cur, m.group(1), m.group(2)))

if not rows:
    print("no nodes found for %r" % want)
    raise SystemExit(1)

print("%d node(s) on nets matching %r:" % (len(rows), want))
for net, ref, pin in rows:
    print("   %-70s %s.%s" % (net, ref, pin))