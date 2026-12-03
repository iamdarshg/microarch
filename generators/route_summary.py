"""Summarise a Copperline route report without guessing its shape.

The report's `failures` is a list (not a dict), and an earlier inline reader died
on `.items()`, which is the kind of thing that makes a good run look unreadable.
This prints the fields that decide whether the output is worth transplanting.
"""
import json
import sys
from collections import Counter

path = sys.argv[1] if len(sys.argv) > 1 else r"work/run7/route-run7.json"
d = json.load(open(path, encoding="utf-8"))

print("status                %s" % d.get("status"))
print("connected_terminals   %s" % d.get("connected_terminals"))
print("input_legal           %s  (violations %s)"
      % (d.get("input_legal"), d.get("input_violation_count")))
for k in ("terminals", "terminal_count", "nets", "net_count", "tasks",
          "tasks_total", "vias", "total_length_mm", "elapsed_ms", "epochs"):
    if k in d:
        print("%-21s %s" % (k, d[k]))

f = d.get("failures")
if isinstance(f, list):
    print()
    print("failures: %d rows" % len(f))
    reasons = Counter(r.get("reason") for r in f if isinstance(r, dict))
    for reason, n in reasons.most_common():
        print("   %-22s %d" % (reason, n))
    nets = Counter(r.get("net") for r in f if isinstance(r, dict))
    print("   worst nets:", nets.most_common(6))
elif isinstance(f, dict):
    print()
    print("failures (dict):", {k: v for k, v in f.items()})
else:
    print()
    print("failures: %r" % (f,))

pa = d.get("plane_access")
if isinstance(pa, list):
    print()
    print("plane_access entries: %d" % len(pa))
    if pa:
        print("   sample:", json.dumps(pa[0])[:200])