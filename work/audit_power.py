"""Power-rail audit of the exported KiCad netlist.

Line-wise parse (net blocks nest, so a regex over the whole file would cross
blocks).  A rail with 2 nodes (cap + SoC ball) is dead even though the project's
own orphan check -- which only flags 1-node nets -- passes it.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "generators"))
import nets as N  # noqa: E402

NETLIST = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.environ.get("TEMP", "/tmp"), "audit.net")

NET_RE = re.compile(r'\(net \(code "([^"]*)"\) \(name "([^"]*)"\)')
NODE_RE = re.compile(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)')


def load(path):
    """net name -> [(ref, pin)], plus ref -> value."""
    nets, cur = {}, None
    text = open(path, encoding="utf-8", errors="replace").read()
    for line in text.splitlines():
        m = NET_RE.search(line)
        if m:
            cur = m.group(2)
            nets.setdefault(cur, [])
            continue
        m = NODE_RE.search(line)
        if m and cur:
            nets[cur].append((m.group(1), m.group(2)))
    return nets


def load_values(path):
    """ref -> (value, lib_id) from the (comp ...) blocks, line-wise."""
    vals, cur = {}, None
    ref_re = re.compile(r'\(comp \(ref "([^"]+)"\)')
    val_re = re.compile(r'\(value "([^"]*)"\)')
    lib_re = re.compile(r'\(libsource \(lib "([^"]*)"\) \(part "([^"]*)"\)')
    for line in open(path, encoding="utf-8", errors="replace"):
        m = ref_re.search(line)
        if m:
            cur = m.group(1)
            vals[cur] = ["", ""]
            continue
        if cur:
            m = val_re.search(line)
            if m and not vals[cur][0]:
                vals[cur][0] = m.group(1)
            m = lib_re.search(line)
            if m and not vals[cur][1]:
                vals[cur][1] = m.group(1) + ":" + m.group(2)
    return vals


def cap_uf(val):
    """'100nF' -> 0.1 (uF).  '33uF' -> 33.  Returns None if not a capacitor."""
    m = re.match(r"^\s*([\d.]+)\s*(n|u|p|m)?F\s*$", val or "", re.I)
    if not m:
        return None
    q = float(m.group(1))
    return {"n": 1e-3, "u": 1.0, "p": 1e-6, "m": 1e3, None: 1.0}[
        (m.group(2) or "").lower() or None] * q


# ---------------------------------------------------------------- rail names
# Anything that reads like a supply net.  Kept deliberately generous: the point
# is to find rails the design forgot, so a false positive costs one table row.
RAIL_RE = re.compile(
    r"(^|/)(VCC|VDD|VDDA|VCCA|VCCIO|VCC3V3|VSYS|VBAT|VREF|VTT|VCC_|VDD_|"
    r"AVDD|PVDD|MIPI_CSI_|MIPI_DSI_|DDR_VREF|VCCA_|SW\d?_|FB3_DIV|CHG_PMID|"
    r"PMID|VBUS|VBUCK|PMUIO|OTP_VCC|VDC)", re.I)
# Nets that merely mention a rail but are not one.
NOT_RAIL = re.compile(r"(GND|PWR_FLAG|_EN$|_PWRON|_SLEEP|_INT$|_SCL$|_SDA$)")


def is_rail(name):
    tail = name.split("/")[-1]
    if NOT_RAIL.search(tail):
        return False
    return bool(RAIL_RE.search(tail))


nets = load(NETLIST)
vals = load_values(NETLIST)

# ------------------------------------------------- source classification
# A node is a real source for the rail if it can push current onto it:
#   * a connector / battery terminal
#   * a PMIC output pin or an inductor terminal (buck rails live across L)
#   * a 0R link whose OTHER terminal is on a different, driven rail
#   * a PWR_FLAG assertion
J_CONNECTORS = re.compile(r"^J\d+")
PWR_FLAG_RE = re.compile(r"(?i)pwr_flag")

# pin function per ref, so we can name the source
def other_end(netname, ref, pin):
    for (r, p) in nets.get(netname, []):
        if r == ref and p != pin:
            return p
    return None


def pin_net_lookup():
    """(ref, pin) -> net name, for finding the far side of a series part."""
    out = {}
    for nn, nodes in nets.items():
        for (r, p) in nodes:
            out[(r, p)] = nn
    return out


PIN_NET = pin_net_lookup()


def driver_of(netname, node, depth=0):
    """Return a description if this node is a source of `netname`, else None."""
    ref, pin = node
    val, lib = vals.get(ref, ("", ""))

    # power-flag assertions
    if PWR_FLAG_RE.search(lib) or PWR_FLAG_RE.search(val):
        return "PWR_FLAG"
    # connector / battery
    if J_CONNECTORS.match(ref):
        return "connector %s.%s" % (ref, pin)
    # inductor terminal: buck rail after the switch node
    if ref.upper().startswith("L"):
        return "inductor %s.%s" % (ref, pin)
    # fixed regulators / load switches / chargers
    if ref.upper().startswith(("U", "VR", "IC")) and depth < 2:
        rv = (val or "").upper()
        if any(k in rv for k in ("RK809", "TPS63070", "TPS51200", "BQ25895",
                                 "TPS2561", "MAX98357", "TLV")):
            return "%s %s pin %s (%s)" % (rv, ref, pin, val)
        return "IC %s pin %s (val=%r lib=%s)" % (ref, pin, val, lib)
    # 0R / resistor link: driven only if the far side is a rail with a source
    if ref.upper().startswith("R") and depth < 3:
        far = other_end(netname, ref, pin)
        if far is not None:
            fn = PIN_NET.get((ref, far))
            if fn and fn != netname and is_rail(fn):
                # recurse into the far rail's own nodes
                for n2 in nets.get(fn, []):
                    d = driver_of(fn, n2, depth + 1)
                    if d:
                        return "0R %s %s->%s via %s" % (ref, netname, fn, d)
    return None


rows = []
for name in sorted(nets):
    if not is_rail(name):
        continue
    nodes = nets[name]
    n = len(nodes)
    drivers = []
    for nd in nodes:
        d = driver_of(name, nd)
        if d:
            drivers.append((nd, d))
    caps = [(r, p, cap_uf(vals.get(r, ("", ""))[0]))
            for (r, p) in nodes if r.upper().startswith("C")]
    caps = [(r, v) for (r, p, v) in [(a, b, c) for (a, b, c) in caps] if v]
    total = sum(c[1] for c in caps)
    smallest = min((c[1] for c in caps), default=None)
    has_100n = any(abs(c[1] - 0.1) < 1e-9 for c in caps)
    if n == 1:
        cls = "DANGLING"
    elif drivers:
        cls = "DRIVEN"
    else:
        cls = "SINK-ONLY"
    rows.append(dict(name=name, n=n, cls=cls, drivers=[d for _, d in drivers],
                     nodes=nodes, total=total, smallest=smallest,
                     has_100n=has_100n, ncap=len(caps)))

print("=" * 100)
print("NETLIST:", NETLIST)
print("nets: %d   nodes: %d   rails: %d"
      % (len(nets), sum(len(v) for v in nets.values()), len(rows)))
print("=" * 100)

for r in rows:
    print("\n### %-28s nodes=%-4d %s" % (r["name"], r["n"], r["cls"]))
    if r["drivers"]:
        for d in r["drivers"]:
            print("      DRIVER: %s" % d)
    print("      total=%.3f uF  smallest=%s uF  100nF=%s  caps=%d"
          % (r["total"], r["smallest"], "yes" if r["has_100n"] else "NO",
             r["ncap"]))
    print("      nodes: %s" % ", ".join("%s.%s" % (a, b) for a, b in r["nodes"]))

print("\n\n" + "=" * 100)
print("SINK-ONLY / DANGLING (defects):")
for r in rows:
    if r["cls"] != "DRIVEN":
        print("  %-28s %-10s n=%-3d %s" % (
            r["name"], r["cls"], r["n"],
            ", ".join("%s.%s" % (a, b) for a, b in r["nodes"])))

json.dump([{k: v for k, v in r.items() if k != "nodes"} | {
    "nodes": ["%s.%s" % (a, b) for a, b in r["nodes"]]} for r in rows],
          open(os.path.join(ROOT, "work", "audit_power.json"), "w"),
          indent=1)