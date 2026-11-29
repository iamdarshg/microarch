"""Dedent lines 192.. of swap_mic2.py by one level.

The patch that added the `--at` option replaced the loop head with a
less-indented version but left the body at the old depth, which put the entire
body AFTER `return 1` in the load-failure branch -- syntactically valid, and
completely unreachable. That is why every run printed "tested 0 placements".
"""
import io
import os

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "swap_mic2.py")

with io.open(PATH, encoding="utf-8") as fh:
    lines = fh.readlines()

# locate the body: everything from the first "fp.SetOrientationDegrees" up to the
# line that prints the search result
start = None
end = None
for i, ln in enumerate(lines):
    if start is None and ln.strip() == "fp.SetOrientationDegrees(rot)":
        start = i
    if ln.startswith('    print("tested %d placements" % tried)'):
        end = i
        break
assert start is not None, "anchor not found"
assert end is not None, "end anchor not found"
assert start < end, "anchors out of order"

changed = 0
for i in range(start, end):
    if lines[i].startswith("    ") and not lines[i].startswith("    \n"):
        lines[i] = lines[i][4:]
        changed += 1

with io.open(PATH, "w", encoding="utf-8") as fh:
    fh.writelines(lines)
print("dedented %d line(s) from %d to %d" % (changed, start + 1, end))