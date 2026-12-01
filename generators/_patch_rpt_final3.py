"""Delete the stale duplicate DRC counters paragraph left by _patch_rpt_final2.

The previous patch's end anchor matched an EARLIER occurrence of
"track_dangling 199`, `via_dangling 199`" than the block it was meant to
replace, so the old paragraph survived and now sits below the new one.
Deletion is anchored on the stale values themselves (752 / 40 of 275) so it
cannot remove the corrected paragraph.
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"
s = io.open(P, encoding="utf-8").read()

DUP = """**The three counters that matter, and why they differ:** DRC unconnected GROUPS
499 (one per disconnected island), ratsnest LINKS open 752 (one per missing
connection; higher because one group can hold several), and nets complete 40 of
275. Quoting any one of them alone as "how routed is it" is wrong.

"""
assert s.count(DUP) == 1, "duplicate paragraph not found exactly once: %d" % s.count(DUP)
s = s.replace(DUP, "", 1)

OLD = "blocks = 427 violations + 499 unconnected"
NEW = "blocks = 436 violations + 499 unconnected"
assert s.count(OLD) == 1, "427 anchor count %d" % s.count(OLD)
s = s.replace(OLD, NEW, 1)

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("removed the duplicate counters paragraph, 427 -> 436")
for k in ("752", "40 of\n275", "427 violations"):
    print(("STILL PRESENT " if k in s else "gone          "), repr(k))