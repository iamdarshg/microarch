"""Summarise a kicad-cli ERC report by violation type.

Rationale: `label_dangling` fires on every short stub (proven in block b14 --
connectivity is real, ERC just flags it), so the raw count is useless. Count by
rule so a REAL problem has a chance of being visible.
"""
import collections
import os
import re
import sys


def main(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    m = re.search(r"Found (\d+) violations", text)
    print(m.group(0) if m else "no summary line")
    cnt = collections.Counter(re.findall(r"^\[(\w+)\]", text, re.M))
    for k, v in cnt.most_common():
        print("  %-24s %d" % (k, v))
    # Detail for the rules that usually mean a genuine defect.
    for rule in ("multiple_net_names", "same_local_global_label",
                 "pin_to_pin", "power_pin_not_driven", "lib_symbol_issues"):
        hits = [l for l in text.splitlines() if l.startswith("[" + rule)]
        if hits:
            print("\n%s:" % rule)
            for h in hits[:12]:
                print("   ", h[:170])


if __name__ == "__main__":
    main(sys.argv[1])