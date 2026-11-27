"""Design-intent test for sheet 12 (GPIO, debug UART header, recovery button).

Written from the REQUIREMENT side, not from the current file. It fails on the
sheet as it stands today (three test pads, no header, no recovery button, 27
no-connected video balls) and passes only when the sheet carries:

  * J1301 = PZ127-1-04-Z (LCSC C5372827), 1x4 1.27 mm, pins
    1 = VCC_3V3, 2 = UART0_TX_M0, 3 = UART0_RX_M0, 4 = GND.
    3V3 and not 1V8 because sheet 01 ties PMUIO0 -> VCC3V3_PMU (`nets.py:111`)
    and VCCIO1/5/6 -> VCC_3V3 (`sheet_01_soc.py:130-137`); GPIO0 is the 3.3 V
    always-on domain, so a 1.8 V header would be the wrong rail.
  * TP103 kept; TP101/TP102 gone. Nothing depends on either pad: the only
    references are `verify_project.SINGLE_OK` (an allowance list) and
    `placement.ORDER` (a packing order).
  * SW1301 = TS-1187A-B-A-B (LCSC C318884) pulling RECOVERY_N **UP** through
    R1301 1 kOhm to VCC_1V8. Pull-up is the whole point: sheet 01 already ties
    RECOVERY_N to GND through R116 10 kOhm (`sheet_01_soc.py:291`), so a
    pull-down button could never change the strap. VCC_1V8 and not VCC_3V3
    because SARADC0_IN1 is a 1.8 V analog pin (F26, unit 11).
  * all 16 EXP_GPIO_A0..A7 / B0..B7 nets defined, each bound to one real unit-12
    ball, each a GLOBAL label (a local one does not cross sheets -- measured in
    research/io/test_label_mix.py).
  * DSI_PWM still on N2; every one of the 28 unit-12 balls either labelled or
    carrying a no_connect marker (11 are left unused after the 16 + N2).

Run:  python generators\\test_sheet12.py
Exit code 0 = pass. Each failure prints what is missing and why it matters.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

KICAD_CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
GEN = os.path.join(HERE, "sheet_12_gpio.py")
SHEET = os.path.join(ROOT, "kicad", "small-board", "12_gpio.kicad_sch")

# ball -> EXP net. Chosen to give the daughter two COMPLETE SPI buses, three
# complete 4-wire UARTs, two I2C pairs and one PWM instead of spreading single
# signals across the ribbon. Every ball here is GPIO3_C/D or GPIO4_A/B -- the
# set `sheet_01_soc.py:130-137` sources from VCC_3V3 (VCCIO1/5/6).
# Within a group the ribbon runs CLK, CSN0, MOSI, MISO (and TX, RX, CTS, RTS),
# which is the order a SPI/UART daughter's own pinout reads in, so the order
# changed from the first draft of this table while the SET of balls did not.
# Both orderings are electrically identical; only net names moved.
EXPECTED = {
    "EXP_GPIO_A0": ("Y2", "GPIO3_D6"),    # SPI1_CLK_M0
    "EXP_GPIO_A1": ("W2", "GPIO3_D7"),    # SPI1_CSN0_M0
    "EXP_GPIO_A2": ("AA1", "GPIO4_A2"),   # SPI1_MOSI_M0
    "EXP_GPIO_A3": ("AA2", "GPIO4_A3"),   # SPI1_MISO_M0
    "EXP_GPIO_A4": ("N3", "GPIO4_B6"),    # SPI2_CLK_M0
    "EXP_GPIO_A5": ("M3", "GPIO4_B5"),    # SPI2_CSN0_M0
    "EXP_GPIO_A6": ("T3", "GPIO3_D3"),    # SPI2_MOSI_M0
    "EXP_GPIO_A7": ("R2", "GPIO3_D2"),    # SPI2_MISO_M0
    "EXP_GPIO_B0": ("W3", "GPIO4_A5"),    # UART1_TX_M1
    "EXP_GPIO_B1": ("W1", "GPIO4_A6"),    # UART1_RX_M1
    "EXP_GPIO_B2": ("V3", "GPIO4_B0"),    # UART1_CTSN_M1 / UART6_RX_M1
    "EXP_GPIO_B3": ("V2", "GPIO4_A7"),    # UART1_RTSN_M1 / UART6_TX_M1
    "EXP_GPIO_B4": ("AC1", "GPIO4_B2"),   # UART9_TX_M0
    "EXP_GPIO_B5": ("AC2", "GPIO4_B3"),   # UART9_RX_M0
    "EXP_GPIO_B6": ("AA3", "GPIO4_A4"),   # PWM13_M0
    "EXP_GPIO_B7": ("U2", "GPIO4_A1"),    # PWM12_M0
}

UNIT12 = ("U1", "AA3", "W3", "AC1", "N1", "N2", "P3", "P2", "R3", "W1", "V2",
          "R1", "R2", "T3", "AB3", "AB2", "Y2", "V3", "T2", "AC2", "W2", "Y3",
          "U2", "AA1", "AA2", "N3", "M2", "M3")
USED = {"N2"} | {b for b, _g in EXPECTED.values()}
UNUSED = tuple(b for b in UNIT12 if b not in USED)


def fail(msg):
    print("FAIL:", msg)
    return False


def parse_nets(text):
    nets, cur = {}, None
    for line in text.splitlines():
        m = re.search(r'\(net \(code "[^"]*"\) \(name "([^"]*)"\)', line)
        if m:
            cur = m.group(1)
            nets[cur] = []
            continue
        m = re.search(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', line)
        if m and cur:
            nets[cur].append((m.group(1), m.group(2)))
    return nets


def component_pins(text, ref):
    out = {}
    for net, nodes in parse_nets(text).items():
        for r, p in nodes:
            if r == ref:
                out[p] = net
    return out


def main():
    ok = True
    if len(UNIT12) != 28:
        return 1 if fail("UNIT12 table is %d balls, not 28" % len(UNIT12)) else 0
    if len(UNUSED) != 28 - 1 - 16:
        return 1 if fail("expected %d unused balls, table says %d"
                         % (28 - 1 - 16, len(UNUSED))) else 0

    r = subprocess.run([sys.executable, "-X", "utf8", GEN],
                       capture_output=True, text=True, cwd=ROOT)
    if r.returncode != 0:
        return 1 if fail("generator exited %d\n%s\n%s"
                         % (r.returncode, r.stdout[-2000:],
                            r.stderr[-2000:])) else 0
    if not os.path.exists(SHEET):
        return 1 if fail("no %s after the generator ran" % SHEET) else 0
    src = open(SHEET, encoding="utf-8").read()

    # ---------------------------------------------------------------- parts
    for want, why in (
            ("J1301", "the debug UART header is the whole point of the sheet"),
            ("SW1301", "the recovery / MaskROM button"),
            ("R1301", "the 1k series resistor that makes the button a pull-up"),
            ("TP103", "the ground probe pad, kept on purpose"),
            ("PZ127-1-04-Z", "header symbol must be the 1.27 mm 1x4"),
            ("C5372827", "header LCSC code"),
            ("C318884", "switch LCSC code")):
        if want not in src:
            ok = fail("%s missing (%s)" % (want, why))
    # A raw substring test would fire on the note that SAYS the pads are gone,
    # so look for an actual symbol instance instead.
    for gone, why in (("TP101", "header replaces the TX pad"),
                      ("TP102", "header replaces the RX pad")):
        if re.search(r'\(property "Reference" "%s"' % gone, src):
            ok = fail("%s is still placed on the sheet (%s)" % (gone, why))

    # ------------------------------------------------------------- labels
    globals_ = set(re.findall(r'\(global_label "([^"]+)"', src))
    for net in list(EXPECTED) + ["DSI_PWM", "UART0_TX_M0", "UART0_RX_M0",
                                 "RECOVERY_N"]:
        if net not in globals_:
            ok = fail("%s is not a GLOBAL label -- a local one does not cross "
                      "sheets" % net)
    nc = len(re.findall(r"\(no_connect", src))
    if nc != len(UNUSED):
        ok = fail("expected %d no_connect markers on unit 12, found %d"
                  % (len(UNUSED), nc))

    # ------------------------------------------------------------- netlist
    d = tempfile.mkdtemp(prefix="s12_")
    net = os.path.join(d, "s12.net")
    r = subprocess.run([KICAD_CLI, "sch", "export", "netlist", "-o", net,
                        SHEET], capture_output=True, text=True)
    if r.returncode != 0:
        return 1 if fail("netlist export failed rc=%d %s"
                         % (r.returncode, (r.stderr or "")[:600])) else 0
    text = open(net, encoding="utf-8", errors="replace").read()
    nets = parse_nets(text)

    for exp, (ball, gpio) in EXPECTED.items():
        nodes = nets.get(exp, [])
        if ("U1", ball) not in nodes:
            ok = fail("%s does not reach U1.%s (%s); nodes %s"
                      % (exp, ball, gpio, nodes))
        if len(nodes) != 1:
            ok = fail("%s has %d nodes on this sheet, expected exactly the "
                      "one SoC ball: %s" % (exp, len(nodes), nodes))

    hs = component_pins(text, "J1301")
    for pin, netname, why in (("1", "VCC_3V3", "3V3 reference"),
                              ("2", "UART0_TX_M0", "console TX"),
                              ("3", "UART0_RX_M0", "console RX"),
                              ("4", "GND", "ground")):
        if pin not in hs:
            ok = fail("J1301.%s is not in any net (%s); full map %s"
                      % (pin, why, hs))
        elif hs[pin] != netname:
            ok = fail("J1301.%s should be %s (%s) but is %s"
                      % (pin, netname, why, hs[pin]))

    sw = component_pins(text, "SW1301")
    if not sw:
        ok = fail("SW1301 has no nets at all")
    else:
        if "RECOVERY_N" not in sw.values():
            ok = fail("SW1301 does not reach RECOVERY_N: %s" % sw)
        if "GND" in sw.values():
            ok = fail("SW1301 has a pin on GND: %s -- a pull-DOWN button "
                      "cannot force maskrom when R116 already holds the strap "
                      "low" % sw)
        series = set(sw.values()) - {"RECOVERY_N"}
        if not series:
            ok = fail("SW1301 sits directly across RECOVERY_N with no series "
                      "part: %s" % sw)

    r1 = component_pins(text, "R1301")
    if not r1:
        ok = fail("R1301 has no nets at all")
    else:
        vals = set(r1.values())
        if "VCC_1V8" not in vals:
            ok = fail("R1301 is not tied to VCC_1V8: %s (SARADC0_IN1 is a "
                      "1.8 V pin; 3.3 V would over-drive it)" % r1)
        # R1301 is a SERIES part, so it must NOT sit directly on RECOVERY_N:
        # the node between it and the switch is what the button pulls up.
        if "RECOVERY_N" in vals:
            ok = fail("R1301 sits directly on RECOVERY_N, so there is no series "
                      "resistance: %s" % r1)
        mid = set(r1.values()) - {"VCC_1V8"}
        if not mid:
            ok = fail("R1301 has both pins on VCC_1V8: %s" % r1)
        elif series and not (mid & series):
            ok = fail("R1301 and SW1301 do not share the series node: "
                      "R=%s SW=%s" % (r1, sw))
        else:
            for net in mid:
                if net == "GND":
                    ok = fail("R1301's bottom pin is GND, not the switch node: "
                              "%s" % r1)

    if nets.get("DSI_PWM") != [("U1", "N2")]:
        ok = fail("DSI_PWM is not U1.N2 alone: %s" % nets.get("DSI_PWM"))

    # a ball in BOTH the netmap and nc= keeps its label and leaves a one-node
    # orphan; that is the failure this check exists for.
    for ball in UNIT12:
        nodes = [n for n, v in nets.items() if ("U1", ball) in v]
        if len(nodes) > 1:
            ok = fail("ball %s appears in %d nets: %s" % (ball, len(nodes),
                                                          nodes))
    tp = component_pins(text, "TP103")
    if tp.get("1") != "GND":
        ok = fail("TP103 is not on GND: %s" % tp)

    print("parts: J1301/SW1301/R1301/TP103 present, TP101/TP102 gone")
    print("globals: %d label names, %d no_connect markers"
          % (len(globals_), nc))
    print("J1301 = %s" % hs)
    print("SW1301 = %s ; R1301 = %s" % (sw, r1))
    print("EXP nets bound: %d/%d"
          % (sum(1 for e in EXPECTED if nets.get(e) == [("U1",
                                                        EXPECTED[e][0])]),
             len(EXPECTED)))
    print("PASS" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())