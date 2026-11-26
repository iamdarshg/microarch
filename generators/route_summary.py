"""Print a copperline route or verify report as ~12 lines instead of 40 KB.

WHY. A `route --json` report on this board is 1.4-40 KB of nested JSON, and its
`verification.unconnected` list can be hundreds of entries of one terminal each.
Reading it inline wastes context on repetition; the numbers that decide the next
step are a handful.

Usage: python -X utf8 generators\\route_summary.py <report.json>
"""
import json
import sys
from collections import Counter


def load(path):
    txt = open(path, encoding="utf-8").read()
    dec = json.JSONDecoder()
    i, docs = 0, []
    while i < len(txt):
        while i < len(txt) and txt[i] in " \r\n\t":
            i += 1
        if i >= len(txt):
            break
        o, j = dec.raw_decode(txt, i)
        docs.append(o)
        i = j
    return docs[0] if docs else {}


def main(argv):
    if not argv:
        print("usage: route_summary.py <report.json>")
        return 2
    d = load(argv[0])
    st = d.get("stats", {})
    print("status      %s / %s" % (d.get("status"), d.get("result_category")))
    print("terminals   %s connected, %s remaining of %s"
          % (d.get("connected_terminals"), d.get("remaining_terminals"),
             d.get("total_terminals")))
    print("route       %s/%s nets, %s/%s tasks, %s vias, %.1f mm, %s ms"
          % (st.get("nets_routed"), st.get("nets_total"),
             st.get("tasks_routed"), st.get("tasks_total"),
             st.get("via_count"), st.get("length_mm", 0.0), st.get("time_ms")))
    print("hierarchy   guided %s / fallback %s"
          % (st.get("hierarchy_guided_tasks"), st.get("hierarchy_fallback_tasks")))
    e = d.get("escape", {})
    if e:
        print("escape      %s/%s pads (%s infeasible)"
              % (e.get("pads_escaped"), e.get("pads_total"),
                 e.get("pads_infeasible")))
        rs = Counter(e.get("unresolved_reasons") or [])
        if rs:
            print("            reasons: %s"
                  % ", ".join("%s=%d" % kv for kv in rs.most_common(3)))
    f = d.get("failures") or []
    if f:
        cats = Counter(x.get("category", "?") for x in f)
        why = Counter(x.get("reason", "?") for x in f)
        print("failures    %d  %s" % (len(f), dict(cats)))
        print("            reasons: %s" % dict(why.most_common(4)))
        for x in f[:2]:
            print("            %s net=%r %s"
                  % (x.get("reason"), x.get("net_name"), (x.get("blockers") or [])[:1]))
    v = d.get("verification", {}).get("violations") or d.get("violations") or []
    if v:
        by = Counter("%s/%s" % (x.get("type"), x.get("rule")) for x in v)
        print("violations  %d  %s" % (len(v), dict(by.most_common(4))))
        zones = Counter(x.get("layer") for x in v)
        print("            layers: %s" % dict(zones.most_common(4)))
        nets = Counter(x.get("net_a") for x in v)
        print("            net_a:  %s" % dict(nets.most_common(4)))
    un = d.get("verification", {}).get("unconnected") or []
    if un:
        bynet = Counter(x.get("net_name") for x in un)
        print("unconnected %d terminals; worst nets: %s"
              % (len(un), dict(bynet.most_common(5))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))