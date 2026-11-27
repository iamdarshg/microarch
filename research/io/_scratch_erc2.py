"""ERC violations restricted to my two sheets, plus duplicate-pin and
annotation-error investigation on the project netlist."""
import json
import sys
import collections
import re

data = json.load(open(sys.argv[1], encoding="utf-8"))
items = []
for sheet in data.get("sheets", []):
    for v in sheet.get("violations", []):
        v = dict(v)
        v["_sheet"] = sheet.get("path", "")
        items.append(v)

MYSHEETS = ("/04 Power", "/08 USB")
print("=== ERC ON MY SHEETS ===")
counts = collections.Counter()
for v in items:
    if any(s in v["_sheet"] for s in MYSHEETS):
        counts[(v["_sheet"], v.get("type"))] += 1
for (sh, t), n in sorted(counts.items()):
    print("  %-18s %-32s %d" % (sh, t, n))

print("\n=== NON-pin_to_pin VIOLATIONS ON MY SHEETS (detail) ===")
for v in items:
    if not any(s in v["_sheet"] for s in MYSHEETS):
        continue
    if v.get("type") == "pin_to_pin":
        continue
    print("  [%s] %s :: %s" % (v.get("severity"), v.get("type"),
                               v.get("description")))
    print("      sheet=%s" % v["_sheet"])
    for it in v.get("items", []):
        print("        - %s" % it.get("description"))

print("\n=== ALL label_dangling / global_label_dangling / same_local_global ===")
for v in items:
    if v.get("type") in ("label_dangling", "global_label_dangling",
                         "same_local_global_label"):
        sh = v["_sheet"]
        desc = v.get("description")
        loc = ""
        for it in v.get("items", []):
            d = it.get("description") or ""
            if "Label" in d or "label" in d:
                loc = d
        print("  %-24s %-28s %s | %s" % (sh[:24], v.get("type"), desc, loc))