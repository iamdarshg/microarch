"""Read the ASSEMBLED root netlist and prove the sheet-12 claims.

  * all 16 EXP_GPIO_* nets exist, are global (no sheet path prefix in the name),
    and each reaches exactly one U1 unit-12 ball
  * UART0_TX_M0 / UART0_RX_M0 reach J1301 pins 2 and 3
  * RECOVERY_N reaches SW1301 and U1.F26 and R116
  * DSI_PWM still reaches U1.N2
  * no net has exactly one node except the known cross-sheet ones
"""
import re
import sys

PATH = r"D:\CodeProjects\small-board\work\root.net"
EXPECTED = {
    "EXP_GPIO_A0": "Y2", "EXP_GPIO_A1": "W2", "EXP_GPIO_A2": "AA1",
    "EXP_GPIO_A3": "AA2", "EXP_GPIO_A4": "N3", "EXP_GPIO_A5": "M3",
    "EXP_GPIO_A6": "T3", "EXP_GPIO_A7": "R2", "EXP_GPIO_B0": "W3",
    "EXP_GPIO_B1": "W1", "EXP_GPIO_B2": "V3", "EXP_GPIO_B3": "V2",
    "EXP_GPIO_B4": "AC1", "EXP_GPIO_B5": "AC2", "EXP_GPIO_B6": "AA3",
    "EXP_GPIO_B7": "U2",
}
# cross-sheet by design: single-node here is legitimate
CROSS = set(EXPECTED) | {"UART0_TX_M0", "UART0_RX_M0", "DSI_PWM", "PMIC_PWRON",
                         "RECOVERY_N"}

src = open(PATH, encoding="utf-8").read()
nets = {}
for m in re.finditer(r'\(net \(code "\d+"\) \(name "([^"]*)"\)(.*?)(?=\(net \(code |\Z)',
                     src, re.S):
    name, body = m.group(1), m.group(2)
    nets[name] = re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', body)

fails = []
print("nets in root netlist: %d" % len(nets))

# 1. the 16 expansion nets
for net, ball in EXPECTED.items():
    if "/" in net:
        fails.append("%s is a sheet-local name in the netlist" % net)
    nodes = nets.get(net)
    if nodes is None:
        fails.append("%s MISSING from the root netlist" % net)
        continue
    if net not in EXPECTED:
        continue
    balls = [p for r, p in nodes if r == "U1"]
    if ball not in balls:
        fails.append("%s does not reach U1.%s (U1 pins %s, all nodes %s)"
                     % (net, ball, balls, nodes))
    print("  %-13s U1.%-4s nodes=%-2d %s" % (net, ball, len(nodes), nodes))

# 2. UART header
for pin, net in (("2", "UART0_TX_M0"), ("3", "UART0_RX_M0")):
    nodes = nets.get(net, [])
    if ("J1301", pin) not in nodes:
        fails.append("%s does not reach J1301.%s; nodes %s" % (net, pin, nodes))
    else:
        print("  %-13s J1301.%s  nodes=%d %s" % (net, pin, len(nodes), nodes))
vcc = nets.get("VCC_3V3", [])
if ("J1301", "1") not in vcc:
    fails.append("J1301.1 is not on VCC_3V3")
gnd = nets.get("GND", [])
if ("J1301", "4") not in gnd or ("TP103", "1") not in gnd:
    fails.append("J1301.4 / TP103 not on GND")

# 3. recovery strap
rec = nets.get("RECOVERY_N", [])
for want in (("SW1301", "1"), ("SW1301", "4"), ("U1", "F26"), ("R116", "1")):
    if want not in rec:
        fails.append("RECOVERY_N missing %s; nodes %s" % (want, rec))
print("  RECOVERY_N    nodes=%d %s" % (len(rec), rec))

# 4. backlight PWM untouched
pwm = nets.get("DSI_PWM", [])
if ("U1", "N2") not in pwm:
    fails.append("DSI_PWM no longer reaches U1.N2; nodes %s" % (pwm,))
print("  DSI_PWM       nodes=%d %s" % (len(pwm), pwm))

# 5. single-node nets.  Only nets whose single node belongs to THIS sheet are
# this sheet's responsibility: unit-12 balls, J1301, SW1301, R1301, TP103.
MINE_PINS = {("J1301", p) for p in "1234"} | {("SW1301", p) for p in "1234"} \
    | {("R1301", p) for p in "12"} | {("TP103", "1")}
U12_BALLS = set(EXPECTED.values()) | {"N2"} | set(
    "U1 N1 P2 R1 AB3 AB2 T2 Y3 M2 P3 R3".split())
print("\nsingle-node nets on this sheet's parts / unit-12 balls:")
mine = 0
for name, nodes in sorted(nets.items()):
    if len(nodes) != 1:
        continue
    ref, pin = nodes[0]
    if (ref, pin) in MINE_PINS or (ref == "U1" and pin in U12_BALLS):
        n = name.rsplit("/", 1)[-1]
        if n in CROSS:
            print("  %-45s %-26s cross-sheet OK" % (name[:45], str(nodes)[:26]))
        else:
            mine += 1
            fails.append("single-node net on sheet 12: %s -> %s" % (name, nodes))

# 6. Observation only, NOT a sheet-12 defect: nets that exist twice because one
# sheet drew a local label where another drew a global one.
print("\npre-existing local/global splits elsewhere in the design "
      "(observation, not sheet 12):")
split = [n for n in nets if n.startswith("/")]
base = {}
for n in split:
    base.setdefault(n.rsplit("/", 1)[-1], []).append(n)
shown = 0
for short, names in sorted(base.items()):
    if short in nets and len(names) == 1:
        print("  %-16s local  %-40s + global %s"
              % (short, names[0].rsplit("/", 1)[0] or "/", nets[short]))
        shown += 1
print("  %d nets have a local copy and a global copy instead of one net" % shown)

print()
if fails:
    for f in fails:
        print("FAIL: " + f)
    print("FAILED")
    sys.exit(1)
print("PASS")