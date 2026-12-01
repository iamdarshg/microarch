"""Set the netlist row to the verified counts (311 nets, 322 parts).

The 307 was my own miscount from counting "(net " occurrences in the file, which
misses nets whose name line wraps. verify_project.py assembles the netlist and is
the authority: 311 nets, 1600 nodes, 322 parts.
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"
s = io.open(P, encoding="utf-8").read()
OLD = "| Netlist | `work/root.net` | 307 nets, 322 components,"
NEW = "| Netlist | `work/root.net` | 311 nets, 322 components,"
assert s.count(OLD) == 1, "netlist anchor %d" % s.count(OLD)
s = s.replace(OLD, NEW, 1)
io.open(P, "w", encoding="utf-8", newline="").write(s)
print("netlist row set to 311 nets / 322 components")