"""Fix copper_diff.py: the board writes every footprint on one indented line and
uses `(footprint "LIB:NAME"` with the quote directly after the keyword, so the
earlier markers `\\n  \\(footprint ` and `\\(segment\\b` never matched -- the tool
reported "footprints 0, segments 0" and a bogus PASS. A checker that finds nothing
must fail rather than pass; that guard is added here too.

Regenerated from the file itself instead of patching, because the marker strings
appear in several places and a partial edit would leave the buggy branch alive.
"""
from pathlib import Path

p = Path(__file__).with_name("copper_diff.py")
src = p.read_text(encoding="utf-8")

OLD_SIG = '''    fps = {}
    for m in re.finditer(r"\\n  \\(footprint ", text):'''
assert OLD_SIG in src, "footprint scan anchor missing"
src = src.replace(OLD_SIG, '''    fps = {}
    for m in re.finditer(r"\\(footprint \\"", text):''')

OLD_SEG = '''    out["segments"] = sorted(re.findall(r"\\(segment\\b[^\\n]*\\)", text))
    out["vias"] = sorted(re.findall(r"\\(via\\b[^\\n]*\\)", text))'''
assert OLD_SEG in src, "segment scan anchor missing"
src = src.replace(OLD_SEG, '''    out["segments"] = sorted(re.findall(r"\\(segment[^\\n]*", text))
    out["vias"] = sorted(re.findall(r"\\(via[^\\n]*", text))''')

OLD_TAIL = 'a, b = buckets(sys.argv[1]), buckets(sys.argv[2])\nbad = 0'
assert OLD_TAIL in src, "tail anchor missing"
src = src.replace(OLD_TAIL, '''a, b = buckets(sys.argv[1]), buckets(sys.argv[2])
bad = 0
# A scan that finds no footprints means the pattern is wrong, not that the two
# boards agree. Refuse to report a pass on an empty population.
if not a["fps"] or not b["fps"]:
    print("ERROR: no footprint parsed (%d, %d) -- marker pattern is wrong"
          % (len(a["fps"]), len(b["fps"])))
    sys.exit(2)''')

# the net list legitimately grows when a pad borrows a net; compare as a set of
# distinct names rather than a multiset of every (net N "name") occurrence.
OLD_NET = '''    out["nets"] = sorted(re.findall(r'\\(net \\d+ "[^"]*"\\)', text))'''
assert OLD_NET in src, "net anchor missing"
src = src.replace(OLD_NET, '''    out["nets"] = sorted(set(re.findall(r'\\(net \\d+ "([^"]*)"\\)', text)))''')

p.write_text(src, encoding="utf-8")
print("patched", p)