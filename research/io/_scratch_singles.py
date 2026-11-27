"""Project netlist: single-node nets + geometry bounds of sheet 08."""
import sys
import collections
sys.path.insert(0, 'research/io')
from _scratch_nl import parse

nets = parse(sys.argv[1])
singles = [(n, v) for n, v in nets.items() if len(v) == 1]
print("PROJECT NETS WITH EXACTLY ONE NODE (%d of %d):" % (len(singles), len(nets)))
for n, v in sorted(singles):
    print("  %-42s %s.%s" % (n[:42], v[0][0], v[0][1]))