"""Summarise KiCad ERC JSON (nested sheets -> violations)."""
import json
import sys
import collections

path = sys.argv[1]
data = json.load(open(path, encoding="utf-8"))

items = []
for sheet in data.get("sheets", []):
    for v in sheet.get("violations", []):
        v = dict(v)
        v["_sheet"] = sheet.get("path", "")
        items.append(v)

print("total violations:", len(items))

by_type = collections.Counter(v.get("type", "?") for v in items)
print("\nBY TYPE:")
for t, n in by_type.most_common():
    print("  %-38s %d" % (t, n))

MINE = ("U401", "U406", "U1201", "J1201", "R1201", "R1202", "R1203", "R1204",
        "R1205", "C1201", "C1202", "R422", "R423", "R424", "R425", "R426",
        "C423", "C426", "C427", "U801", "R421", "R801", "R802")
SHEETS = ("04_power", "08_usb")

print("\nMINE (parts or sheets):")
n = 0
for v in items:
    blob = json.dumps(v, ensure_ascii=False)
    if any(m in blob for m in MINE) or any(s in blob for s in SHEETS):
        n += 1
        print("  [%s] %-32s %s" % (v.get("severity"), v.get("type"),
                                   v.get("description")))
        print("      sheet=%s" % v.get("_sheet"))
        for it in v.get("items", []):
            print("        - %s" % it.get("description"))
print("  (total %d)" % n)

print("\nANNOTATION / DUPLICATE MENTIONS:")
for v in items:
    blob = json.dumps(v, ensure_ascii=False).lower()
    if "annot" in blob or "duplicat" in blob or "unit" in blob:
        print("  [%s] %-32s %s" % (v.get("severity"), v.get("type"),
                                   v.get("description")))
        for it in v.get("items", []):
            print("        - %s" % it.get("description"))