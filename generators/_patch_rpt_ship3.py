"""Fix three internal contradictions left by the previous two report patches.

1. The FAB paragraph still explained the *clearance* eleven as a FAB-bucket
   artifact after clearance had become 0; the explanation now belongs only to
   the history, so it is rewritten as such.
2. isolated_copper was 27 in that paragraph and 26 in the table.
3. The counters paragraph still said 714 links / 74 nets; the board has 716 and 73.
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"
s = io.open(P, encoding="utf-8").read()

OLD = """not the violation count. FAB detail: `isolated_copper 26` only, since `clearance`
is now 0. The tool files `clearance` under FAB because a clearance
defect is normally a fabrication problem; here those eleven are this project's
own lane-router artifact, so read them as ROUTING that the classifier cannot
tell apart. `isolated_copper 27` are zone fragments"""
NEW = """not the violation count. FAB detail is `isolated_copper 26` alone, because
`clearance` is now 0; while it was non-zero the tool filed those eleven under
FAB as well, which was the right bucket for a clearance defect but the wrong
reading here, since they were this project's own lane-router artifact. The 26
are zone fragments"""
assert s.count(OLD) == 1, "fab para anchor %d" % s.count(OLD)
s = s.replace(OLD, NEW, 1)

OLD2 = """499 (one per disconnected island), ratsnest LINKS open 714 (one per missing
connection; higher because one group can hold several), and nets complete 74 of
278."""
NEW2 = """499 (one per disconnected island), ratsnest LINKS open 716 (one per missing
connection; higher because one group can hold several), and nets complete 73 of
278."""
assert s.count(OLD2) == 1, "counters anchor %d" % s.count(OLD2)
s = s.replace(OLD2, NEW2, 1)

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("three contradictions fixed")
for bad in ("isolated_copper 27", "714 (one per", "74 of\n278", "tell apart"):
    print(("STALE " if bad in s else "gone  "), repr(bad))