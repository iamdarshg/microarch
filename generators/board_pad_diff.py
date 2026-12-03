"""Diff two boards footprint by footprint: which pads and outline records changed?

Purpose: a router whose report says `input_legal true` and whose emitted file has
151 fewer pads and one edge segment instead of 37 is losing geometry on the way
out. That claim has to be made per footprint, not as a total, or it cannot be
reported to the router's maintainer as a reproducible defect.

Counts pads by (footprint reference, pad number) so a duplicated pad number is
visible as a count rather than silently collapsing in a set.
"""
import collections
import sys

import pcbnew


def pads_of(path):
    board = pcbnew.LoadBoard(path)
    per = collections.Counter()
    nums = collections.defaultdict(list)
    for fp in board.GetFootprints():
        ref = str(fp.GetReference())
        n = 0
        for p in fp.Pads():
            n += 1
            nums[ref].append(str(p.GetNumber()))
        per[ref] = n
    edges = 0
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            edges += 1
    fps = len(list(board.GetFootprints()))
    return per, nums, edges, fps


a_path, b_path = sys.argv[1], sys.argv[2]
a, an, ae, af = pads_of(a_path)
b, bn, be, bf = pads_of(b_path)

print("A %s" % a_path)
print("  footprints %d  pads %d  edge records %d" % (af, sum(a.values()), ae))
print("B %s" % b_path)
print("  footprints %d  pads %d  edge records %d" % (bf, sum(b.values()), be))
print("delta pads %+d  edge records %+d  footprints %+d"
      % (sum(b.values()) - sum(a.values()), be - ae, bf - af))

lost, gained = [], []
for ref in sorted(set(a) | set(b)):
    da = a.get(ref, 0)
    db = b.get(ref, 0)
    if db < da:
        lost.append((ref, da - db, da, db))
    elif db > da:
        gained.append((ref, db - da, da, db))

print("\nfootprints that LOST pads: %d (total %d pads)"
      % (len(lost), sum(x[1] for x in lost)))
for ref, delta, da, db in lost:
    print("  %-8s %2d -> %2d  (-%d)" % (ref, da, db, delta))
print("\nfootprints that gained pads: %d" % len(gained))
for ref, delta, da, db in gained:
    print("  %-8s %2d -> %2d  (+%d)" % (ref, da, db, delta))

# Which pad numbers disappeared, for the worst offenders only: a full listing of
# 151 pad numbers is noise, but the pattern (all thermal vias? all one side?)
# is the finding.
print("\npad numbers that disappeared, per footprint (worst 12):")
for ref, delta, da, db in sorted(lost, key=lambda x: -x[1])[:12]:
    na = collections.Counter(an[ref])
    nb = collections.Counter(bn.get(ref, []))
    gone = sorted((na - nb).elements())
    print("  %-8s gone: %s" % (ref, ", ".join(gone) if gone else "(no number change)"))