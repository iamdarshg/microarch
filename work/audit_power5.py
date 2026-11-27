"""Final pass: classify EVERY net (not just power-named ones) by pin electrical
type, so a rail with an unusual name cannot hide.  Also extracts the evidence
blocks the report needs verbatim.
"""
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "generators"))
import nets as N  # noqa: E402

NETLIST = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.environ.get("TEMP", "/tmp"), "audit2.net")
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
    return raw[i:j if j > 0 else len(raw)].splitlines()


comps, libpins, nets = {}, {}, {}
ccur = lcur = ncur = None
for line in section("components", "libparts"):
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
for line in section("libparts", "nets"):
    m = LIBPART_RE.search(line)
    if m:
        lcur = (m.group(1), m.group(2))
        libpins[lcur] = {}
        continue
    if lcur:
        m = PIN_RE.search(line)
        if m:
            libpins[lcur][m.group(1)] = (m.group(2), m.group(3))
for line in section("nets", None):
    m = NET_RE.search(line)
    if m:
        ncur = m.group(2)
        nets[ncur] = []
        continue
    m = NODE_RE.search(line)
    if m and ncur:
        nets[ncur].append((m.group(1), m.group(2)))


def pi(ref, pin):
    c = comps.get(ref, {})
    return libpins.get((c.get("lib", ""), c.get("part", "")), {}).get(
        pin, ("", "unknown"))


CAP_RE = re.compile(r"^\s*([\d.]+)\s*(n|u|p|m)?F", re.I)


def uf(v):
    m = CAP_RE.match(v or "")
    if not m:
        return None
    return float(m.group(1)) * {"n": 1e-3, "u": 1.0, "p": 1e-6,
                                "m": 1e3}.get((m.group(2) or "u").lower(), 1.0)


PINNET, REFNETS = {}, defaultdict(set)
for nn, nodes in nets.items():
    for (r, p) in nodes:
        PINNET[(r, p)] = nn
        REFNETS[r].add(nn)

LOWZ_VAL = re.compile(r"^\s*(0\s*(R|Ω|ohm)?|[\d.]+\s*(u|n|µ)H|[\d.]+\s*R\s*$)",
                      re.I)
OUT_NAME = re.compile(r"(VREFOUT|REFOUT|_OUT\d*$|OUT$)", re.I)


def is_low_z(ref, val):
    if re.match(r"^(L|FB)\d+$", ref):
        return True
    if re.match(r"^R\d+$", ref):
        return bool(LOWZ_VAL.match(val or ""))
    return False


def sources(net, depth=0, seen=None):
    seen = seen if seen is not None else set()
    out = []
    for (ref, pin) in nets.get(net, []):
        if (ref, pin) in seen or depth > 4:
            continue
        seen.add((ref, pin))
        nm, tp = pi(ref, pin)
        c = comps.get(ref, {})
        val = c.get("value") or ""
        lib = "%s:%s" % (c.get("lib", ""), c.get("part", ""))
        if tp == "power_out":
            out.append("power_out %s.%s '%s'" % (ref, pin, nm))
            continue
        # SoC reference outputs are typed bidirectional in the symbol but the
        # ball name says the ball DRIVES the reference (DDR_VREFOUT).
        if ref == "U1" and OUT_NAME.search(nm or ""):
            out.append("SoC ref-out %s.%s '%s'" % (ref, pin, nm))
            continue
        if "pwr_flag" in lib.lower() or "PWR_FLAG" in val.upper():
            out.append("PWR_FLAG %s.%s" % (ref, pin))
            continue
        if re.match(r"^J\d+$", ref):
            out.append("connector %s.%s '%s'" % (ref, pin, nm))
            continue
        if is_low_z(ref, val) and depth < 4:
            for far in REFNETS.get(ref, ()):
                if far == net:
                    continue
                for s in sources(far, depth + 1, seen):
                    out.append("%s -> %s(%s)" % (s, ref, val))
    return out


SUP = json.load(open(os.path.join(ROOT, "research", "rk3562",
                                 "pin_names.json"), encoding="utf-8"))["names"]

rows = []
for name, nodes in nets.items():
    tail = name.split("/")[-1]
    srcs = sorted(set(sources(name)))
    powin = ["%s.%s '%s'" % (r, p, pi(r, p)[0]) for (r, p) in nodes
             if pi(r, p)[1] == "power_in"]
    socsup = ["%s.%s '%s'" % (r, p, pi(r, p)[0]) for (r, p) in nodes
              if r == "U1" and N._is_power_name(pi(r, p)[0])]
    capsl = [(r, comps[r]["value"], uf(comps[r]["value"])) for (r, p) in nodes
             if re.match(r"^C\d+$", r)]
    caps = [(r, u) for r, v, u in capsl if u is not None]
    rows.append(dict(net=tail, full=name, n=len(nodes), srcs=srcs,
                     nsrc=len(srcs), powin=powin, socsup=socsup,
                     ncap=len(caps), total=round(sum(u for _, u in caps), 4),
                     smallest=min((u for _, u in caps), default=None),
                     has100=any(abs(u - .1) < 1e-9 for _, u in caps),
                     caps=["%s=%s" % (r, v) for r, v, u in capsl],
                     nodes=["%s.%s" % x for x in nodes]))

print("=" * 108)
print("ALL NETS  %s  nets=%d nodes=%d"
      % (os.path.basename(NETLIST), len(nets), sum(len(v) for v in nets.values())))
print("=" * 108)

print("\n### 1. NETS THAT CARRY A LOAD BUT HAVE NO SOURCE  (the defect class)")
n = 0
for r in rows:
    if r["nsrc"] == 0 and (r["powin"] or r["socsup"]):
        n += 1
        print("  %-42s n=%-3d %s" % (r["net"][:42], r["n"],
                                     ", ".join(r["nodes"])))
        if r["powin"]:
            print("        power_in loads: %s" % ", ".join(r["powin"]))
        if r["socsup"]:
            print("        SoC supply balls: %s" % ", ".join(r["socsup"]))
print("  -> %d net(s)" % n)

print("\n### 2. ONE-NODE NETS (the orphan check's own scope)")
one = [r for r in rows if r["n"] == 1]
print("  %d net(s)%s" % (len(one), ": " + ", ".join(r["net"] for r in one[:12])
                         if one else ""))

print("\n### 3. DRIVEN BUT NO LOAD AT ALL (regulator -> its own cap only)")
for r in rows:
    if r["nsrc"] and not r["powin"] and not r["socsup"] and not r["n"] > 2:
        print("  %-26s n=%-2d src=%-34s caps=%s"
              % (r["net"], r["n"], r["srcs"][0][:34], ", ".join(r["caps"])))

print("\n### 4. POWER-LOOKING RAILS WITH FULL DETAIL")
PWR = re.compile(r"(^|_)(VCC|VDD|VDDA|VCCA|VCCIO|VSYS|VBAT|VREF|VTT|AVDD|PMID|"
                 r"VBUS|VCC3V3|VCC1V8|VCC2V8|MIPI_CSI_|MIPI_DSI_|EMMC_)", re.I)
for r in sorted(rows, key=lambda d: (d["nsrc"] == 0, -d["n"])):
    if not PWR.search(r["net"]) or r["n"] < 2:
        continue
    print("\n  %-24s n=%-3d cls=%-9s uF=%-8.2f min=%-7s 100nF=%-3s ncap=%-2d "
          "loads=%d soc=%d"
          % (r["net"], r["n"], "DRIVEN" if r["nsrc"] else "SINK-ONLY",
             r["total"], ("%.4g" % r["smallest"]) if r["smallest"] else "-",
             "Y" if r["has100"] else "N", r["ncap"],
             len(r["powin"]), len(r["socsup"])))
    print("       src  : %s" % (r["srcs"][0] if r["srcs"] else "<NONE>"))
    print("       caps : %s" % (", ".join(r["caps"]) or "-"))
    if r["socsup"] and len(r["socsup"]) <= 4:
        print("       SoC  : %s" % ", ".join(r["socsup"]))

print("\n### 5. SPECIFIC CHECKS")
for want in ("VDD_CPU", "VCC3V3_SYS", "CHG_PMID", "VTT", "VSYS", "VBAT"):
    for r in rows:
        if r["net"] == want:
            print("  %-12s total=%.2fuF ncap=%d 100nF=%s  [%s]"
                  % (want, r["total"], r["ncap"], r["has100"],
                     ", ".join(r["caps"])))
print("\n  VCC_RTC is a PIN of U301, not a net. Its net + caps:")
for r in rows:
    if any(x.startswith("U301.45") for x in r["nodes"]):
        print("    pin45 net=%s  n=%d caps=[%s] src=[%s]"
              % (r["net"], r["n"], ", ".join(r["caps"]),
                 r["srcs"][0] if r["srcs"] else "NONE"))

print("\n### 6. COMPONENT PRESENCE")
for ref in ("U1202", "Q401", "U203", "U403", "U402", "U401"):
    print("  %-7s %s" % (ref, "PRESENT %s=%s" % (
        comps[ref]["part"], comps[ref]["value"]) if ref in comps else "ABSENT"))
print("  DNP / unparsed-value parts: %s"
      % [r for r in sorted(comps) if uf(comps[r]["value"]) is None
         and re.match(r"^C\d+$", r)][:20])
for nn, nodes in nets.items():
    for (r, p) in nodes:
        if r == "U402" and p == "8":
            print("  BQ25895 OTG pin 8 -> %s  (%d nodes: %s)"
                  % (nn.split("/")[-1], len(nets[nn]),
                     ", ".join("%s.%s" % x for x in nets[nn])))

json.dump(rows, open(os.path.join(ROOT, "work", "audit_final.json"), "w"),
          indent=1)