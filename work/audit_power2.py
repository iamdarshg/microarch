"""Power-rail audit v2 -- uses KiCad pin electrical types, not name guesses.

v1 was wrong in a way worth recording: it called any `U*` supply pin a "driver",
so every sink read as DRIVEN and the audit found zero defects.  The netlist
already carries the answer in `(libpart ... (pins (pin (num) (name) (type))))`
-- `power_out` is a source, `power_in` is a sink, `passive` is a pass element
that only conducts if its far end is driven.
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
COMP_RE = re.compile(r'\(comp \(ref "([^"]+)"\)')
VAL_RE = re.compile(r'\(value "([^"]*)"\)')
LIBSRC_RE = re.compile(r'\(libsource \(lib "([^"]*)"\) \(part "([^"]*)"\)')
LIBPART_RE = re.compile(r'\(libpart \(lib "([^"]*)"\) \(part "([^"]*)"\)')
PIN_RE = re.compile(r'\(pin \(num "([^"]*)"\) \(name "([^"]*)"\) \(type "([^"]*)"\)')


def parse(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    lines = text.splitlines()

    nets, cur = {}, None
    comps, ccur = {}, None
    libpins, lcur = {}, None     # (lib,part) -> {num: (name, type)}
    in_libparts = False

    for line in lines:
        s = line.strip()
        if s.startswith("(libparts"):
            in_libparts = True
        if in_libparts:
            m = LIBPART_RE.search(line)
            if m:
                lcur = (m.group(1), m.group(2))
                libpins[lcur] = {}
                continue
            if lcur:
                m = PIN_RE.search(line)
                if m:
                    libpins[lcur][m.group(1)] = (m.group(2), m.group(3))
                    continue

        m = NET_RE.search(line)
        if m:
            cur = m.group(2)
            nets.setdefault(cur, [])
            continue
        m = NODE_RE.search(line)
        if m and cur:
            nets[cur].append((m.group(1), m.group(2)))
            continue

        m = COMP_RE.search(line)
        if m:
            ccur = m.group(1)
            comps[ccur] = {"value": "", "lib": "", "part": ""}
            continue
        if ccur:
            m = VAL_RE.search(line)
            if m and not comps[ccur]["value"]:
                comps[ccur]["value"] = m.group(1)
                continue
            m = LIBSRC_RE.search(line)
            if m:
                comps[ccur]["lib"], comps[ccur]["part"] = m.group(1), m.group(2)
    return nets, comps, libpins


CAP_RE = re.compile(r"^\s*([\d.]+)\s*(n|u|p|m)?F\b", re.I)


def cap_uf(val):
    m = CAP_RE.match(val or "")
    if not m:
        return None
    q = float(m.group(1))
    mult = {"n": 1e-3, "u": 1.0, "p": 1e-6, "m": 1e3}.get(
        (m.group(2) or "u").lower(), 1.0)
    return q * mult


nets, comps, libpins = parse(NETLIST)


def pin_info(ref, pin):
    c = comps.get(ref, {})
    lp = libpins.get((c.get("lib", ""), c.get("part", "")), {})
    return lp.get(pin, ("", "unknown"))


def is_rail(name):
    tail = name.split("/")[-1]
    if re.search(r"(GND|_EN$|_PWRON|_SLEEP|_INT$|_SCL$|_SDA$|PGOOD|CLK32K|"
                 r"XIN|XOUT|BATDIV|PMIC_VDC|_IRQ|_BUSY|RESET)", tail, re.I):
        return False
    return bool(re.search(
        r"(^|/|_)(VCC|VDD|VDDA|VCCA|VCCIO|VSYS|VBAT|VREF|VTT|AVDD|PMID|VBUS|"
        r"VCC3V3|VCC1V8|VCC2V8|VCC_|VDD_|DDR_VREF|MIPI_CSI_|MIPI_DSI_|SW\d_|"
        r"FB3_DIV)", tail, re.I))


# (ref,pin) -> net, for the far side of a series element
PINNET = {}
for nn, nodes in nets.items():
    for (r, p) in nodes:
        PINNET[(r, p)] = nn

PASS = re.compile(r"^(R|L|FB|F|D)\d+$")


def source_kind(ref, pin, netname, depth=0, seen=None):
    """Return a description if (ref,pin) can put current on `netname`."""
    seen = seen or set()
    if (ref, pin) in seen or depth > 4:
        return None
    seen.add((ref, pin))

    name, ptype = pin_info(ref, pin)
    c = comps.get(ref, {})
    lib = (c.get("lib") or "") + ":" + (c.get("part") or "")
    val = c.get("value") or ""

    if ptype == "power_out":
        return "power_out %s.%s (%s, %s) val=%s" % (ref, pin, name, lib, val)
    if re.search(r"(?i)pwr_flag", lib + val):
        return "PWR_FLAG %s.%s" % (ref, pin)
    if re.match(r"^J\d+", ref):
        return "connector %s.%s pin '%s'" % (ref, pin, name)
    if re.match(r"^TP\d+", ref):
        return None
    # series pass element: driven only if the far end is driven
    if PASS.match(ref) and depth < 4:
        siblings = [(r, p) for (r, p) in nets.get(netname, [])
                    if r == ref and p != pin]
        for (r2, p2) in siblings:
            far = PINNET.get((r2, p2))
            if far and far != netname:
                for (r3, p3) in nets.get(far, []):
                    if (r3, p3) == (ref, p2):
                        continue
                    d = source_kind(r3, p3, far, depth + 1, seen)
                    if d:
                        return "%s %s.%s->%s via %s" % (
                            ref, ref, pin, netname, d)
    return None


rows = []
for name in sorted(nets):
    if not is_rail(name):
        continue
    nodes = nets[name]
    srcs = []
    for (r, p) in nodes:
        d = source_kind(r, p, name)
        if d:
            srcs.append(d)
    caps = []
    for (r, p) in nodes:
        if re.match(r"^C\d+$", r):
            u = cap_uf(comps.get(r, {}).get("value"))
            if u:
                caps.append((r, u))
    total = sum(u for _, u in caps)
    smallest = min((u for _, u in caps), default=None)
    has100 = any(abs(u - 0.1) < 1e-9 for _, u in caps)
    sink_pins = []
    for (r, p) in nodes:
        nm, tp = pin_info(r, p)
        if tp == "power_in":
            sink_pins.append("%s.%s '%s'" % (r, p, nm))
    cls = "DANGLING" if len(nodes) == 1 else ("DRIVEN" if srcs else "SINK-ONLY")
    rows.append(dict(name=name, n=len(nodes), cls=cls, srcs=srcs,
                     nodes=["%s.%s" % (a, b) for a, b in nodes],
                     total=round(total, 4), smallest=smallest, has100=has100,
                     ncaps=len(caps), sinks=sink_pins,
                     soc_pins=[s for s in sink_pins if s.startswith("U1.")]))

print("=" * 108)
print("NETLIST: %s" % NETLIST)
print("nets=%d nodes=%d rails=%d libparts=%d"
      % (len(nets), sum(len(v) for v in nets.values()), len(rows), len(libpins)))
print("=" * 108)
for r in rows:
    print("\n%-26s n=%-4d %-10s uF=%-8.3f min=%-8s 100nF=%-3s caps=%d SoCpins=%d"
          % (r["name"], r["n"], r["cls"], r["total"], r["smallest"],
             "yes" if r["has100"] else "NO", r["ncaps"], len(r["soc_pins"])))
    for s in r["srcs"][:4]:
        print("    src : %s" % s)
    if not r["srcs"]:
        print("    NODES: %s" % ", ".join(r["nodes"]))

print("\n\n" + "=" * 108)
print("NOT DRIVEN:")
bad = [r for r in rows if r["cls"] != "DRIVEN"]
for r in bad:
    print("  %-26s %-10s n=%-3d nodes: %s"
          % (r["name"], r["cls"], r["n"], ", ".join(r["nodes"])))
if not bad:
    print("  (none)")

# ------------------------------------------------------- duplicate refs
from collections import Counter
refc = Counter()
for nn, nodes in nets.items():
    for (r, p) in nodes:
        refc[r] += 1
print("\n" + "=" * 108)
print("CAPS MISSING 100nF (rail has no high-frequency cap):")
for r in rows:
    if r["ncaps"] and not r["has100"]:
        print("  %-26s caps=%d total=%.3fuF min=%sus" % (
            r["name"], r["ncaps"], r["total"], r["smallest"]))

json.dump(rows, open(os.path.join(ROOT, "work", "audit_power.json"), "w"),
          indent=1)