"""Power-rail audit v4 -- final.

Three earlier versions were wrong, and the failure modes are worth keeping:

v1  inferred sources from reference prefixes (any `U*` = driver), so every sink
    read DRIVEN and the audit found zero defects.  Name prefixes cannot tell a
    regulator output from an IC supply pin.
v2  switched to KiCad pin electrical types (power_out = source, power_in =
    sink) -- correct -- but its series-element recursion looked for the far pin
    of the same component *inside the current net*, which never matches, so
    every 0R link and every buck inductor read as an open circuit.
v3  fixed the recursion but sectioned the netlist wrongly (nets come AFTER
    libparts, not before) and reported nets=0 -- a silent zero, not a crash.
v3b fixed sections but the recursion then walked through a RED LED and through
    10k dividers, so rails read "driven" via a diode or a 100k/150k tap.

v4 rules:
  * a source is a `power_out` pin, a connector pin (J*), a PWR_FLAG, or a
    low-impedance series element (0R link, ferrite bead, buck inductor) whose
    far side is itself strictly sourced.  Resistors above ~1R, diodes, LEDs
    and capacitor-coupled paths are NOT conduction paths.
  * a rail is any net carrying a capacitor, a power_out pin, or an RK3562
    supply ball by name -- then filtered to power-looking names.
  * supply coverage uses research/rk3562/pin_names.json['names'] (ball ->
    ball name), because the RK3562 symbol types its supply balls
    `bidirectional`/`input`, never `power_in`.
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
raw = open(NETLIST, encoding="utf-8", errors="replace").read()

NET_RE = re.compile(r'\(net \(code "([^"]*)"\) \(name "([^"]*)"\)')
NODE_RE = re.compile(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)')
COMP_RE = re.compile(r'\(comp \(ref "([^"]+)"\)')
VAL_RE = re.compile(r'\(value "([^"]*)"\)')
LIBSRC_RE = re.compile(r'\(libsource \(lib "([^"]*)"\) \(part "([^"]*)"\)')
LIBPART_RE = re.compile(r'\(libpart \(lib "([^"]*)"\) \(part "([^"]*)"\)')
PIN_RE = re.compile(r'\(pin \(num "([^"]+)"\) \(name "([^"]*)"\) \(type "([^"]*)"\)')


def section(tag, nxt):
    i = raw.find("\n  (%s" % tag)
    j = raw.find("\n  (%s" % nxt) if nxt else len(raw)
    assert i >= 0
    return raw[i:j if j > 0 else len(raw)].splitlines()


COMPS_L, LIB_L, NET_L = (section("components", "libparts"),
                         section("libparts", "nets"),
                         section("nets", None))

comps, libpins, nets = {}, {}, {}
ccur, lcur, ncur = None, None, None
multi = Counter()

for line in COMPS_L:
    m = COMP_RE.search(line)
    if m:
        ccur = m.group(1)
        multi[ccur] += 1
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

for line in LIB_L:
    m = LIBPART_RE.search(line)
    if m:
        lcur = (m.group(1), m.group(2))
        libpins[lcur] = {}
        continue
    if lcur:
        m = PIN_RE.search(line)
        if m:
            libpins[lcur][m.group(1)] = (m.group(2), m.group(3))

for line in NET_L:
    m = NET_RE.search(line)
    if m:
        ncur = m.group(2)
        nets[ncur] = []
        continue
    m = NODE_RE.search(line)
    if m and ncur:
        nets[ncur].append((m.group(1), m.group(2)))


def pin_info(ref, pin):
    c = comps.get(ref, {})
    return libpins.get((c.get("lib", ""), c.get("part", "")), {}).get(
        pin, ("", "unknown"))


PINNET, REFNETS = {}, defaultdict(set)
for nn, nodes in nets.items():
    for (r, p) in nodes:
        PINNET[(r, p)] = nn
        REFNETS[r].add(nn)

CAP_RE = re.compile(r"^\s*([\d.]+)\s*(n|u|p|m)?F", re.I)


def cap_uf(val):
    m = CAP_RE.match(val or "")
    if not m:
        return None
    return float(m.group(1)) * {"n": 1e-3, "u": 1.0, "p": 1e-6,
                                "m": 1e3}.get((m.group(2) or "u").lower(), 1.0)


# --- what counts as a conduction path -------------------------------------
LOWZ_REF = re.compile(r"^(R|L|FB)\d+$")
LOWZ_VAL = re.compile(r"^\s*(0\s*(R|Ω|ohm)?|[\d.]+\s*(u|n|µ)H|[\d.]+\s*R"
                      r"(\s|$)|[\d.]+\s*m(Ω|R|ohm))\s*$", re.I)


def is_low_z(ref, val):
    if not LOWZ_REF.match(ref):
        return False
    if ref.startswith(("L", "FB")):
        return True
    return bool(LOWZ_VAL.match(val or ""))


LOGOS = []


def strong_sources(netname, depth=0, seen=None, chain=()):
    """Strictly source this net. Returns [(desc, path)]."""
    seen = seen if seen is not None else set()
    out = []
    for (ref, pin) in nets.get(netname, []):
        if (ref, pin) in seen or depth > 4:
            continue
        seen.add((ref, pin))
        name, ptype = pin_info(ref, pin)
        c = comps.get(ref, {})
        val = c.get("value") or ""
        lib = "%s:%s" % (c.get("lib", ""), c.get("part", ""))

        if ptype == "power_out":
            out.append(("power_out %s.%s '%s' (%s)" % (ref, pin, name, lib),
                        chain + ("%s.%s" % (ref, pin),)))
            continue
        if "pwr_flag" in lib.lower() or "PWR_FLAG" in val.upper():
            out.append(("PWR_FLAG %s.%s" % (ref, pin), chain))
            continue
        if re.match(r"^J\d+$", ref):
            out.append(("connector %s.%s '%s'" % (ref, pin, name),
                        chain + ("%s.%s" % (ref, pin),)))
            continue
        if is_low_z(ref, val) and depth < 4:
            for far in REFNETS.get(ref, ()):
                if far == netname:
                    continue
                for d, path in strong_sources(far, depth + 1, seen,
                                              chain + ("%s(%s)" % (ref, val),)):
                    out.append(("%s via %s(%s)" % (d, ref, val), path))
    return out


SUP = json.load(open(os.path.join(ROOT, "research", "rk3562",
                                 "pin_names.json"), encoding="utf-8"))["names"]
U1NET = {}
for nn, nodes in nets.items():
    for (r, p) in nodes:
        if r == "U1":
            U1NET[p] = nn

# --- rail definition ------------------------------------------------------
STOP = re.compile(r"(GND|_EN$|_PWRON|_SLEEP|_INT$|_SCL$|_SDA$|PGOOD|CLK32K|"
                  r"XIN|XOUT|BATDIV|PMIC_VDC|_IRQ|_BUSY|RESET|_DET$|_DIV$|"
                  r"_SEL$|_CLK$|_RST|VREF(DQ|CA)?$)", re.I)
PWR = re.compile(r"(^|_)(VCC|VDD|VDDA|VCCA|VCCIO|VSYS|VBAT|VREF|VTT|AVDD|PMID|"
                 r"VBUS|VCC3V3|VCC1V8|VCC2V8|MIPI_CSI_|MIPI_DSI_)", re.I)


def soc_supply_on(netname):
    return sorted("%s.%s '%s'" % (r, p, pin_info(r, p)[0])
                  for (r, p) in nets.get(netname, [])
                  if r == "U1" and N._is_power_name(pin_info(r, p)[0]))


rows = []
for name in sorted(nets):
    nodes = nets[name]
    tail = name.split("/")[-1]
    if STOP.search(tail) or not PWR.search(tail):
        continue
    socsup = soc_supply_on(name)
    caps = [(r, cap_uf(comps.get(r, {}).get("value"))) for (r, p) in nodes
            if re.match(r"^C\d+$", r)]
    caps = [(r, u) for r, u in caps if u is not None]
    if not caps and not socsup and not any(
            pin_info(r, p)[1] == "power_out" for r, p in nodes):
        continue
    srcs = strong_sources(name)
    total = sum(u for _, u in caps)
    rows.append(dict(
        name=tail, full=name, n=len(nodes), srcs=sorted({s for s, _ in srcs}),
        total=round(total, 3), smallest=min((u for _, u in caps), default=None),
        ncap=len(caps), has100=any(abs(u - 0.1) < 1e-9 for _, u in caps),
        nodes=["%s.%s" % (a, b) for a, b in nodes],
        socsup=socsup,
        loads=["%s.%s '%s'" % (r, p, pin_info(r, p)[0]) for (r, p) in nodes
               if r != "U1" and re.match(r"^U\d+$", r)
               and pin_info(r, p)[1] in ("power_in", "unspecified",
                                         "bidirectional")],
        unparsed=[r for (r, p) in nodes if re.match(r"^C\d+$", r)
                  and cap_uf(comps.get(r, {}).get("value")) is None]))
    rows[-1]["cls"] = ("DANGLING" if len(nodes) == 1
                       else "DRIVEN" if srcs else "SINK-ONLY")

print("=" * 112)
print("NETLIST %s | nets=%d nodes=%d rails=%d comps=%d"
      % (os.path.basename(NETLIST), len(nets),
         sum(len(v) for v in nets.values()), len(rows), len(comps)))
print("=" * 112)

hdr = "%-30s %-4s %-9s %-9s %-8s %-7s %-4s %-6s %s" % (
    "RAIL", "n", "CLASS", "uF", "min_uF", "100nF", "caps", "SoCsup", "SOURCE")
print(hdr)
print("-" * 112)
for r in sorted(rows, key=lambda d: (d["cls"] != "DRIVEN", -d["n"])):
    print("%-30s %-4d %-9s %-9.2f %-8s %-7s %-4d %-6d %s" % (
        r["name"][:30], r["n"], r["cls"], r["total"],
        ("%.4g" % r["smallest"]) if r["smallest"] else "-",
        "yes" if r["has100"] else "NO", r["ncap"], len(r["socsup"]),
        (r["srcs"][0][:58] if r["srcs"] else "<NONE>")))

print("\n" + "=" * 112)
print("DEFECT CANDIDATES")
bad = [r for r in rows if r["cls"] != "DRIVEN"]
if not bad:
    print("  no undriven power rail")
for r in bad:
    print("\n  %-28s %-9s n=%d  uF=%.2f caps=%d" % (
        r["name"], r["cls"], r["n"], r["total"], r["ncap"]))
    print("    nodes: %s" % ", ".join(r["nodes"]))
    if r["socsup"]:
        print("    SoC supply balls: %s" % ", ".join(r["socsup"]))

print("\n--- the two-node pattern the orphan check misses "
      "(cap + one SoC ball) ---")
hits = 0
for r in rows:
    if r["n"] == 2 and r["ncap"] == 1 and len(r["socsup"]) == 1:
        hits += 1
        print("  %-28s %-9s %s" % (r["name"], r["cls"], ", ".join(r["nodes"])))
print("  (%d such nets)" % hits)

print("\n--- RAILS WITHOUT 100nF ---")
for r in rows:
    if r["ncap"] and not r["has100"]:
        print("  %-30s caps=%-2d total=%8.2fuF min=%.4guF"
              % (r["name"], r["ncap"], r["total"], r["smallest"]))
print("\n--- >50uF BULK, NO 100nF PARTNER ---")
for r in rows:
    if r["total"] > 50 and not r["has100"]:
        print("  %-30s total=%.1fuF" % (r["name"], r["total"]))
print("\n--- UNPARSED CAP VALUES ---")
print("  %s" % (sorted({comps[r]['value'] for r in comps
                        if re.match(r'^C\d+$', r)
                        and cap_uf(comps[r]['value']) is None}) or "none"))
print("\n--- DUPLICATE REFS ---")
print("  %s" % (["%s x%d" % (k, v) for k, v in multi.items() if v > 1]
                or "none"))

# ---- supply-ball coverage ------------------------------------------------
print("\n" + "=" * 112)
print("RK3562 SUPPLY BALL COVERAGE  (balls named by _is_power_name)")
undriven, badmap, ok = [], [], 0
for ball, bname in sorted(SUP.items()):
    if not N._is_power_name(str(bname)):
        continue
    rail = N.rail_for(str(bname))
    net = U1NET.get(ball)
    if not net:
        badmap.append((ball, bname, rail, "NOT IN NETLIST"))
        continue
    srcs = strong_sources(net)
    if srcs:
        ok += 1
    else:
        undriven.append((ball, bname, rail, net))
print("  supply balls: %d | on a strictly-sourced net: %d | on an undriven "
      "net: %d | not in netlist: %d"
      % (ok + len(undriven) + len(badmap), ok, len(undriven), len(badmap)))
for ball, bname, rail, net in undriven:
    print("  !! UNDRIVEN %-6s %-26s rail=%-20s net=%s nodes=%s"
          % (ball, bname, rail, net, ", ".join("%s.%s" % x
                                               for x in nets[net])))
for row in badmap:
    print("  !! %s %s rail=%s %s" % row)

json.dump(rows, open(os.path.join(ROOT, "work", "audit_power4.json"), "w"),
          indent=1)