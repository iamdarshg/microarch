"""Print every region's route result as one table line, from the reports.

WHY A TABLE AND NOT THE REPORTS. Ten route reports are 10 x ~40 KB of nested
JSON; reading them individually burns context and obscures the one comparison
that matters: which regions completed, which still have terminals unconnected,
and how long each took. Same reason route_summary.py exists, one level up.

Usage: python -X utf8 generators\\region_report.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DIR = os.path.join(ROOT, "work", "regions")
REGIONS = ["storage", "gpio", "audio", "camera", "display",
           "halow", "wifi", "pmic", "powerin", "ddr"]


def load(path):
    txt = open(path, encoding="utf-8").read()
    dec = json.JSONDecoder()
    i, best = 0, {}
    while i < len(txt):
        while i < len(txt) and txt[i] in " \r\n\t":
            i += 1
        if i >= len(txt):
            break
        try:
            o, j = dec.raw_decode(txt, i)
        except json.JSONDecodeError:
            break
        if isinstance(o, dict) and "status" in o:
            best = o
        i = j
    return best


def main(argv):
    print("%-9s %-9s %6s %6s %7s %7s %8s %6s"
          % ("region", "status", "nets", "tasks", "unconn", "vias", "length", "secs"))
    tot = {"nets": 0, "done": 0, "unconn": 0, "vias": 0, "len": 0.0, "regions": 0}
    for r in REGIONS:
        p = os.path.join(DIR, r + "_routed.json")
        if not os.path.exists(p):
            print("%-9s %-9s" % (r, "-"))
            continue
        d = load(p)
        st = d.get("stats", {})
        v = d.get("verification", {})
        unr = len(v.get("unconnected") or [])
        mine = d.get("remaining_terminals", unr)
        ok = d.get("status") == "COMPLETE" and v.get("ok")
        print("%-9s %-9s %3d/%-3d %3d/%-3d %7d %7d %8.1f %6.0f"
              % (r, "OK" if ok else d.get("status", "?"),
                 st.get("nets_routed", 0), st.get("nets_total", 0),
                 st.get("tasks_routed", 0), st.get("tasks_total", 0),
                 mine, st.get("via_count", 0), st.get("length_mm", 0.0),
                 st.get("time_ms", 0) / 1000.0))
        tot["regions"] += 1
        tot["nets"] += st.get("nets_routed", 0)
        tot["done"] += 1 if ok else 0
        tot["unconn"] += mine
        tot["vias"] += st.get("via_count", 0)
        tot["len"] += st.get("length_mm", 0.0)

    print("-" * 66)
    print("regions %d, complete %d, nets %d, vias %d, length %.1f mm, "
          "unconnected terminals %d"
          % (tot["regions"], tot["done"], tot["nets"], tot["vias"],
             tot["len"], tot["unconn"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))