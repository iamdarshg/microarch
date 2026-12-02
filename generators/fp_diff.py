"""Show exactly which lines differ inside one footprint of two boards."""
import re
import sys
import difflib


def block(text, ref):
    i = text.index('(property "Reference" "%s"' % ref)
    start = text.rfind("(footprint ", 0, i)
    depth, j = 0, start
    while True:
        c = text[j]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                break
        j += 1
    return text[start:j + 1]


a_path, b_path, ref = sys.argv[1], sys.argv[2], sys.argv[3]
a = block(open(a_path, encoding="utf-8").read(), ref)
b = block(open(b_path, encoding="utf-8").read(), ref)
al, bl = a.split("\n"), b.split("\n")
print("%s: %d -> %d lines" % (ref, len(al), len(bl)))
shown = 0
for line in difflib.unified_diff(al, bl, lineterm="", n=0):
    if line.startswith(("+++", "---", "@@")):
        continue
    if line[:1] in "+-":
        print(line[:160])
        shown += 1
        if shown >= 12:
            break
print("total differing lines:", sum(1 for x in difflib.unified_diff(al, bl, lineterm="", n=0)
                                    if x[:1] in "+-" and not x.startswith(("+++", "---"))))