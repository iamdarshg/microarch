"""Correct the DRC bucket table: FAB 38 / ROUTING 897, of 935 total.

_dct_rpt_final2 wrote FAB 27 / ROUTING 398, which came from subtracting the
clearance count instead of reading the tool. generators/drc_classes.py parses
the TEXT report and counts unconnected_items INTO the ROUTING bucket, so the
bucket total is 436 violations + 499 unconnected = 935, and FAB is
isolated_copper 27 + clearance 11 = 38.

Also states honestly that the tool files clearance under FAB while these eleven
are this project's own lane-router artifact, not a fabrication defect.
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"
s = io.open(P, encoding="utf-8").read()

OLD = """| bucket | count | meaning |
|---|---|---|
| **FAB** | **27** | a real fabrication/assembly defect in the copper that exists |
| **ROUTING** | **398** | disappears when the net is routed; not a defect in what is there |
| **COSMETIC** | **0** | silkscreen - all of it is now clean |

FAB detail: `isolated_copper 27`. These are zone fragments"""

NEW = """| bucket | count | meaning |
|---|---|---|
| **FAB** | **38** | a real fabrication/assembly defect in the copper that exists |
| **ROUTING** | **897** | disappears when the net is routed; not a defect in what is there |
| **COSMETIC** | **0** | silkscreen - all of it is now clean |

The buckets total 935, which is 436 violations plus 499 unconnected items:
`drc_classes.py` counts `unconnected_items` into ROUTING, so the bucket sum is
not the violation count. FAB detail: `isolated_copper 27` plus the `clearance`
11 described below. The tool files `clearance` under FAB because a clearance
defect is normally a fabrication problem; here those eleven are this project's
own lane-router artifact, so read them as ROUTING that the classifier cannot
tell apart. `isolated_copper 27` are zone fragments"""

assert s.count(OLD) == 1, "table anchor count %d" % s.count(OLD)
s = s.replace(OLD, NEW, 1)
io.open(P, "w", encoding="utf-8", newline="").write(s)
print("bucket table corrected: FAB 38 / ROUTING 897 of 935")