"""Power-rail audit v3.

v1 lesson: name-prefix heuristics cannot tell a regulator output from an IC
supply pin -- v1 read every sink as DRIVEN and found zero defects.
v2 lesson: KiCad pin electrical types (`power_out` / `power_in` / `passive`)
ARE authoritative, but the series-element recursion must find the *other pin
of the same component across all nets*; v2 looked for it inside the current
net only, so every 0R link and every buck inductor read as an open circuit.

v3 also: parse cap values with tolerance ("22uF 10V"), flag duplicate refs,
and check every RK3562 supply ball against generators/nets.py rail_for().
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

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
PIN_RE = re.compile(r'\(pin \(num "([^"]+)"\) \(name "([^"]*)"\) \(type "([^"]*)"\)')

raw = open(NETLIST, encoding="utf-8", errors="replace").read()

# Section order in a kicadsexpr netlist is NOT what you would guess:
#   header / (sheets ..) / (components ..) / (libparts ..) / (nets ..)
# nets is LAST.  v3.0/v3.1 assumed nets came before libparts and partitioned
# the file on that assumption, so the net walk saw an empty string and the
# audit reported nets=0 -- a silent zero, not a crash.  Slice explicitly.
def section(tag, nxt):
    i = raw.find("\n  (%s" % tag)
    assert i >= 0, "no (%%s section" % tag
    j = raw.find("\n  (%s" % nxt) if nxt else len(raw)
    return raw[i:j if j > 0 else len(raw)].splitlines()


COMP_LINES = section("components", "libparts")
LIB_LINES = section("libparts", "nets")
NET_LINES = section("nets", None)

nets, cur = {}, None
comps, ccur, comp_multi = {}, None, Counter()
libpins, lcur = {}, None

for line in LIB_LINES:
    m = LIBPART_RE.search(line)
    if m:
        lcur = (m.group(1), m.group(2))
        libpins.setdefault(lcur, {})
        continue
    if lcur:
        m = PIN_RE.search(line)
        if m:
            libpins[lcur][m.group(1)] = (m.group(2), m.group(3))

for line in COMP_LINES:
    m = COMP_RE.search(line)
    if m:
        ccur = m.group(1)
        comp_multi[ccur] += 1
        comps.setdefault(ccur, {"value": "", "lib": "", "part": ""})
        continue
    if ccur:
        m = VAL_RE.search(line)
        if m and not comps[ccur]["value"]:
            comps[ccur]["value"] = m.group(1)
            continue
        m = LIBSRC_RE.search(line)
        if m:
            comps[ccur]["lib"], comps[ccur]["part"] = m.group(1), m.group(2)

for line in NET_LINES:
    m = NET_RE.search(line)
    if m:
        cur = m.group(2)
        nets.setdefault(cur, [])
        continue
    m = NODE_RE.search(line)
    if m and cur:
        nets[cur].append((m.group(1), m.group(2)))
        continue

# ---------------------------------------------------------------- indices
PINNET, REFNETS = {}, defaultdict(set)
for nn, nodes in nets.items():
    for (r, p) in nodes:
        PINNET[(r, p)] = nn
        REFNETS[r].add(nn)


def pin_info(ref, pin):
    c = comps.get(ref, {})
    return libpins.get((c.get("lib", ""), c.get("part", "")), {}).get(
        pin, ("", "unknown"))


CAP_RE = re.compile(r"^\s*([\d.]+)\s*(n|u|p|m)?F", re.I)


def cap_uf(val):
    m = CAP_RE.match(val or "")
    if not m:
        return None
    return float(m.group(1)) * {"n": 1e-3, "u": 1.0, "p": 1e-6,
                                "m": 1e3}.get((m.group(2) or "u").lower(), 1.0)


PASS = re.compile(r"^(R|L|FB|F|D)\d+$")


def sources(netname, depth=0, seen=None):
    """All real source descriptions for a net (recursing through passives)."""
    seen = seen if seen is not None else set()
    out = []
    for (ref, pin) in nets.get(netname, []):
        if (ref, pin) in seen:
            continue
        seen.add((ref, pin))
        name, ptype = pin_info(ref, pin)
        c = comps.get(ref, {})
        val = c.get("value") or ""

        if ptype == "power_out":
            out.append("power_out %s.%s '%s' (%s:%s)" %
                       (ref, pin, name, c.get("lib"), c.get("part")))
            continue
        if re.search(r"(?i)pwr_flag", (c.get("lib", "") + c.get("part", "")
                                      + val)):
            out.append("PWR_FLAG %s.%s" % (ref, pin))
            continue
        if re.match(r"^J\d+$", ref):
            out.append("connector %s.%s '%s'" % (ref, pin, name))
            continue
        if PASS.match(ref) and depth < 5:
            for far in REFNETS.get(ref, ()):          # other pins of same ref
                if far == netname:
                    continue
                for s in sources(far, depth + 1, seen):
                    out.append("%s(%s) -> %s" % (ref, val, s))
    return out


RAIL_STOP = re.compile(
    r"(GND|_EN$|_PWRON|_SLEEP|_INT$|_SCL$|_SDA$|PGOOD|CLK32K|XIN|XOUT|"
    r"BATDIV|PMIC_VDC|_IRQ|_BUSY|RESET|_DET$|_DIV$|_SEL$|_CLK$|_RST)", re.I)


def is_rail(name):
    tail = name.split("/")[-1]
    if RAIL_STOP.search(tail):
        return False
    return bool(re.search(
        r"(^|_)(VCC|VDD|VDDA|VCCA|VCCIO|VSYS|VBAT|VREF|VTT|AVDD|PMID|VBUS|"
        r"VCC3V3|VCC1V8|VCC2V8|MIPI_CSI_|MIPI_DSI_)", tail, re.I))


rows = []
for name in sorted(nets):
    if not is_rail(name):
        continue
    nodes = nets[name]
    srcs = sources(name)
    caps, ncaps_unknown = [], []
    for (r, p) in nodes:
        if re.match(r"^C\d+$", r):
            u = cap_uf(comps.get(r, {}).get("value"))
            (caps if u else ncaps_unknown).append((r, u))
    total = sum(u for _, u in caps)
    smallest = min((u for _, u in caps), default=None)
    has100 = any(abs(u - 0.1) < 1e-9 for _, u in caps)
    sinks = ["%s.%s '%s'" % (r, p, pin_info(r, p)[0]) for (r, p) in nodes
             if pin_info(r, p)[1] == "power_in"]
    loads_nonsoc = [s for s in sinks if not s.startswith("U1.")]
    cls = "DANGLING" if len(nodes) == 1 else ("DRIVEN" if srcs else
                                              "SINK-ONLY")
    rows.append(dict(name=name, n=len(nodes), cls=cls, srcs=srcs,
                     total=round(total, 4), smallest=smallest, has100=has100,
                     ncaps=len(caps), unknown=[r for r, _ in ncaps_unknown],
                     nodes=["%s.%s" % (a, b) for a, b in nodes],
                     sinks=sinks,
                     soc=sorted({s.split(".")[0] + "." + s.split(".")[1]
                                 for s in sinks if s.startswith("U1.")}),
                     loads=loads_nonsoc))

print("=" * 110)
print("NETLIST %s   nets=%d nodes=%d rails=%d libparts=%d"
      % (os.path.basename(NETLIST), len(nets),
         sum(len(v) for v in nets.values()), len(rows), len(libpins)))
print("=" * 110)
for r in rows:
    print("\n%-26s n=%-3d %-9s uF=%-8.2f min=%-7s 100nF=%-3s caps=%-2d "
          "SoCpin=%-2d LDOloads=%d"
          % (r["name"], r["n"], r["cls"], r["total"],
             ("%.4g" % r["smallest"]) if r["smallest"] else "-",
             "Y" if r["has100"] else "N", r["ncaps"], len(r["soc"]),
             len(r["loads"])))
    for s in r["srcs"][:3]:
        print("     src  %s" % s)
    if r["unknown"]:
        print("     UNPARSED caps: %s" % r["unknown"])
    if not r["srcs"]:
        print("     NODES %s" % ", ".join(r["nodes"]))

print("\n" + "=" * 110)
print("A. NOT DRIVEN")
for r in rows:
    if r["cls"] != "DRIVEN":
        print("  %-26s %-9s n=%-3d %s" % (r["name"], r["cls"], r["n"],
                                          ", ".join(r["nodes"])))
print("\nB. DRIVEN BUT NO SINK AT ALL (rail ends in its own cap)")
for r in rows:
    if r["cls"] == "DRIVEN" and not r["sinks"] and not r["soc"]:
        print("  %-26s n=%-3d caps=%s" % (r["name"], r["n"],
                                          ", ".join(r["nodes"])))

print("\nC. RAILS WITHOUT ANY 100nF")
for r in rows:
    if r["ncaps"] and not r["has100"]:
        print("  %-26s caps=%-2d total=%.2fuF min=%.4guF"
              % (r["name"], r["ncaps"], r["total"], r["smallest"] or 0))

print("\nD. RAILS >50uF BULK WITH NO 100nF")
for r in rows:
    if r["total"] > 50 and not r["has100"]:
        print("  %-26s total=%.2fuF" % (r["name"], r["total"]))

print("\nE. DUPLICATE COMPONENT REFS (annotation)")
dups = [k for k, v in comp_multi.items() if v > 1]
print("  %s" % (", ".join("%s x%d" % (d, comp_multi[d]) for d in dups)
                or "(none)"))

print("\nF. CAPS WITH UNPARSEABLE VALUE")
bad = sorted({comps[r]["value"] for r in comps
              if re.match(r"^C\d+$", r) and not cap_uf(comps[r]["value"])})
print("  %s" % (", ".join(repr(b) for b in bad) or "(none)"))

# ------------------------------------------------- RK3562 ball coverage
print("\n" + "=" * 110)
print("G. RK3562 SUPPLY BALL COVERAGE")
pjn = os.path.join(ROOT, "research", "rk3562", "pin_names.json")
names = json.load(open(pjn, encoding="utf-8"))
if isinstance(names, dict):
    names = names.get("pins") or names.get("names") or list(names.values())
u1_nets = defaultdict(list)
for nn, nodes in nets.items():
    for (r, p) in nodes:
        if r == "U1":
            u1_nets[p].append(nn)
missing, wrong = [], defaultdict(list)
power_balls = []
for ballname in names:
    if not N._is_power_name(str(ballname)):
        continue
    power_balls.append(ballname)
    rail = N.rail_for(str(ballname))
    hit = u1_nets.get(str(ballname), [])
    if not hit:
        missing.append((ballname, rail))
        wrong[rail].append((ballname, "NOT IN NETLIST"))
        continue
    for net in hit:
        if not sources(net):
            wrong[rail].append((ballname, net))
print("  supply balls by _is_power_name(): %d ; U1 balls in netlist(): %d"
      % (len(power_balls), len(u1_nets)))
for rail, items in sorted(wrong.items(), key=lambda kv: str(kv[0])):
    print("  !! rail %-22s %d ball(s): %s"
          % (rail, len(items), ", ".join("%s->%s" % (b, n) for b, n in items)))
if not wrong:
    print("  (every supply ball sits on a DRIVEN net)")
print("  source-less rails: %s"
      % (", ".join(r["name"] for r in rows if r["cls"] != "DRIVEN") or "none"))

json.dump(rows, open(os.path.join(ROOT, "work", "audit_power3.json"), "w"),
          indent=1)