"""Report what a board file actually contains, by counting records in its text.

Why text and not pcbnew: this is a sanity check on the artifact itself (the file
the router and the fab will read), and pcbnew normalises some things on load. It
is also cheap enough to run repeatedly.
"""
import re
import sys

path = sys.argv[1]
t = open(path, encoding="utf-8").read()
print("file            %s (%.2f MB)" % (path, len(t) / 1e6))
print("footprints      %d" % t.count('(footprint "'))
print("distinct nets   %d" % len(set(re.findall(r'\(net (\d+) "', t))))
print("segments        %d" % t.count("(segment (start") if "(segment (start" in t else
      "segments        %d" % len(re.findall(r"\(segment\b", t)))
print("vias            %d" % len(re.findall(r"\(via\b", t)))
print("zones           %d" % len(re.findall(r"\(zone\b", t)))
print("pads            %d" % len(re.findall(r"\(pad \"", t)))
for m in re.finditer(r"\(zone\b[^\n]*", t):
    pass
layers = set(re.findall(r'\(layer "((?:F|B|In\d)\.Cu)"\)', t))
print("copper layers   %s" % ", ".join(sorted(layers)))
print("edge segments   %d" % len(re.findall(r"Edge\.Cuts", t)))