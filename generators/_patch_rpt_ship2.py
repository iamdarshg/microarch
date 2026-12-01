"""Correct the last two 436 references and the bucket total to the shipped board.

Shipped: 424 violations + 499 unconnected = 923 blocks; FAB 26 (isolated_copper
only, clearance now 0), ROUTING 897.
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"
s = io.open(P, encoding="utf-8").read()

PAIRS = [
    ("The buckets total 935, which is 436 violations plus 499 unconnected items:",
     "The buckets total 923, which is 424 violations plus 499 unconnected items:"),
    ("blocks = 436 violations + 499 unconnected, and the JSON report's `violations`",
     "blocks = 424 violations + 499 unconnected, and the JSON report's `violations`"),
]
for old, new in PAIRS:
    assert s.count(old) == 1, "count %d for %r" % (s.count(old), old[:50])
    s = s.replace(old, new, 1)

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("last two 436 references corrected to 424; buckets 923")
for bad in ("436 violations", "935"):
    print(("STALE " if bad in s else "gone  "), repr(bad))