"""Update the via counts after removing the three degenerate vias.

470 vias -> 467, of which 37 blind/buried (was 40). The three removed were
"barrels" whose top and bottom layer were both In4, so they were never drillable
-- which matters because the HDI drill count is quoted in the fab notes.
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"
s = io.open(P, encoding="utf-8").read()

PAIRS = [
    ("470 vias (376 laser microvia + 40 blind/buried HDI + 54 through), 24 zones,",
     "467 vias (376 laser microvia + 37 blind/buried HDI + 54 through), 24 zones,"),
    ("The 54 through vias are GND stitching. The 416\n   HDI barrels are what the drill census shows:",
     "The 54 through vias are GND stitching. The 413\n   HDI barrels are what the drill census shows:"),
]
for old, new in PAIRS:
    n = s.count(old)
    if n != 1:
        print("SKIP (%d): %r" % (n, old[:60]))
        continue
    s = s.replace(old, new, 1)

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("via counts updated")
for pat in ("470 vias", "40 blind/buried", "467 vias", "37 blind/buried"):
    print("  %-20s %d" % (pat, s.count(pat)))