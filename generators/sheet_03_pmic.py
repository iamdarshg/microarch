"""Sheet 03 -- RK809-5 PMIC: all output rails, external passives, sequencing.

RAIL TOPOLOGY (the thing my first draft got wrong, and it is worth stating
because it is not guessable from the RK809 datasheet alone):

    VBAT -> BQ25895 (charger, sheet 13) -> VSYS 3.0..4.35 V
         -> TPS63070 buck-boost (sheet 13) -> VCC3V3_SYS 3.3 V   <-- PMIC INPUT
         -> RK809 VCC1..VCC9, VCC_RTC
         -> RK809 bucks / LDOs / switches -> the SoC's rails

The PMIC's VCC1..VCC9 are INPUTS. Feeding them from LDO6's own output
(`vcc3v3_pmu`, which is what the Rockchip DTS names) would be a bootstrap loop:
LDO6 is supplied FROM VCC1..VCC9, so using it to feed them makes the part
self-starting on no input. `vcc3v3_sys` and `vcc3v3_pmu` are two different nets
and must stay different here.

SWOUT1 makes VCC_3V3 at 3.3 V from a 3.3 V input through 90 mOhm. That only
makes sense with the external 3.3 V stage above, which independently confirms
the rail tree.

Per-rail current budgets are INFERRED from PMIC capability -- Rockchip never
published an RK3562 power-consumption note and there is no RK3562 hardware
design guide. The sheet says so rather than implying a vendor number.

Sequencing is OTP-fixed in the -5 variant (Table 4-4) and is not a board
choice: seq1 BUCK1+LDO2+LDO3, seq2 BUCK2+BUCK5+LDO6/7/8, seq3 BUCK3,
seq4 LDO5+SWOUT1+SWOUT2. BUCK4, LDO1, LDO4, LDO9 come up OFF and Linux enables
them, which is why VDD_GPU/VDD_NPU are silent until DCDC_REG4 is touched.

LAYOUT: A2 is 594 x 420 mm. Left column x 40..320 holds the converters and the
paperwork; right column x 340..590 holds the PMIC and its two front-ends. The
PMIC's own pin-label bands (x 360..406 left, 454..500 right, y 154..246) are
reserved: nothing else may sit in them, which is why the gauge and codec blocks
start at y 270.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import libs  # noqa: F401  registers every project symbol library
from ic_sheet import Part, Res, divider
from sch_idioms import Sheet, snap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT = "small-board"
SHEET = "03_pmic.kicad_sch"

PMIC = "RK809-5:RK809-5"
PMIC_FP = "RK809-5:QFN-68_L7.5-W7.5-P0.40-BL-EP"

PIN = K.pin_names("RK809-5", "RK809-5")

# Net for every pin, keyed by pin NAME. A hard-coded pin number is how a sheet
# ends up driving the wrong ball; names come from the symbol and are asserted
# unique below.
NETS = {
    # control / I2C / system
    "SCL": "PMIC_SCL", "SDA": "PMIC_SDA", "INT": "PMIC_INT",
    "PWRON": "PMIC_PWRON", "SLEEP": "PMIC_SLEEP",
    "RESETB": "SYS_RESET_N", "CLK32K": "PMIC_CLK32K",
    "XIN": "PMIC_XIN", "XOUT": "PMIC_XOUT",
    "BATDIV": "PMIC_BATDIV", "SNSP": "BAT_PACK", "SNSN": "VBAT",
    "VDC": "PMIC_VDC",
    # always-on input rail (the PMIC's supply pins, NOT its own LDO output)
    "VCC1": "VCC3V3_SYS", "VCC2": "VCC3V3_SYS", "VCC3": "VCC3V3_SYS",
    "VCC4": "VCC3V3_SYS", "VCC5": "VCC3V3_SYS", "VCC6": "VCC3V3_SYS",
    "VCC7": "VCC3V3_SYS", "VCC8": "VCC3V3_SYS", "VCC9": "VCC3V3_SYS",
    "VCC_RTC": "VCC3V3_SYS",
    # VBUCK3 pin26 senses regulated BUCK3 output, not its input.
    "VBUCK3": "VCC_DDR",
    # buck switch nodes and feedback
    "SW1": "SW1_VDD_LOGIC", "FB1": "VDD_LOGIC",
    "SW2": "SW2_VDD_CPU", "FB2": "VDD_CPU",
    "SW3": "SW3_VCC_DDR", "FB3": "FB3_DIV",
    "SW4": "SW4_VDD_GPU", "FB4": "VDD_GPU",
    "SW5": "SW5_VCC_1V8", "FB5": "VCC_1V8",
    # LDO outputs
    "LDO1": "VCC2V8_DVP", "LDO2": "VDDA_0V9", "LDO3": "VDDA0V9_PMU",
    "LDO4": "VCCIO_ACODEC", "LDO5": "VCCIO_SD", "LDO6": "VCC3V3_PMU",
    "LDO7": "VCCA_1V8", "LDO8": "VCCA1V8_PMU", "LDO9": "VCC1V8_DVP",
    # load switches
    "SWOUT1": "VCC_3V3", "SWOUT2": "VCC3V3_SD",
    # ground
    "GNDREF": "GND", "EP": "GND",
}

# The codec is in the part but NOT used: the brief specifies a MAX98357A I2S
# amplifier and a PDM microphone, so biasing the RK809's analog codec, charge
# pump and headphone amp only adds noise, parts and quiescent current.
CODEC_NC = [
    "LRCLK", "BCLK", "MCLK", "SDI", "SDO/PDMDATA", "PDMCLK",
    "SPKP_OUT", "VCC_SPK_HP", "SPKN_OUT", "VCC_CPVSS", "CPN", "CPP",
    "VCC_CPVDD", "HPL_OUT", "HP_SNS", "HPR_OUT", "MICIN", "MICIP",
    "VCC_1P8A", "VCC_1P8D", "VREF",
]
ALSO_NC = ["EXT_EN"]  # external HV buck enable; meaningless on a 1S build

# (channel, output rail, inductor ref, Cin ref, Cout refs, L current)
BUCKS = (
    ("1", "VDD_LOGIC", "L301", "C301", ["C302", "C303"], "4A"),
    ("2", "VDD_CPU", "L302", "C304", ["C305", "C306"], "4A"),
    ("3", "VCC_DDR", "L303", "C307", ["C308", "C309"], "3A"),
    ("4", "VDD_GPU", "L304", "C310", ["C311", "C312"], "3A"),
    ("5", "VCC_1V8", "L305", "C313", ["C314", "C315"], "4A"),
)
# channel -> (x, y) on the sheet: three in the first row, two in the second.
# Each buck needs ~34 mm of height: inductor, then the Cin row, then the Cout
# row, each with its own label text. Tighter than this and the FB label lands on
# the Cout bus.
BUCK_POS = ((46.0, 52.0), (112.0, 52.0), (178.0, 52.0),
            (46.0, 120.0), (112.0, 120.0))

LDOS = (
    ("1", "VCC2V8_DVP", "C316"), ("2", "VDDA_0V9", "C317"),
    ("3", "VDDA0V9_PMU", "C318"), ("4", "VCCIO_ACODEC", "C319"),
    ("5", "VCCIO_SD", "C320"), ("6", "VCC3V3_PMU", "C321"),
    ("7", "VCCA_1V8", "C322"), ("8", "VCCA1V8_PMU", "C323"),
    ("9", "VCC1V8_DVP", "C324"),
)
SWITCHES = (("SWOUT1", "VCC_3V3", "C325"), ("SWOUT2", "VCC3V3_SD", "C326"))


def pin_of(name):
    hits = [n for n, nm in PIN.items() if nm == name]
    assert len(hits) == 1, (name, hits)
    return hits[0]


def build(sch):
    S = Sheet(sch, PROJECT)

    num_of = {name: pin_of(name) for name in list(NETS) + CODEC_NC + ALSO_NC}
    assert len(set(num_of.values())) == len(num_of), "duplicate pin mapped twice"

    pmic = Part(S, PMIC, "U301", "RK809-5", 430.0, 200.0, footprint=PMIC_FP,
                description="RK809-5 PMIC: 5 buck / 9 LDO / 2 switch + codec")
    # These six signals leave this sheet, so they must be labelled GLOBAL.
    # `Part.label()` draws a LOCAL label for anything `net_kind()` calls a
    # "signal", and a local label is sheet-scoped: the netlist came out with two
    # disjoint nets per name. Measured before this line existed:
    #   PMIC_SCL     {U301.1, R304.1}  ||  {U1.AG23, R411.1, U401.7, U402.5, U404.7}
    #   PMIC_SDA     {U301.2, R305.1}  ||  {U1.AE23, R412.1, U401.6, U402.6, U404.8}
    #   PMIC_PWRON   {U301.52, R303.1} ||  {SW401.1, SW401.4}
    #   SYS_RESET_N  {U301.67}         ||  {R113.2}
    #   PMIC_CLK32K  {U301.68}         ||  {R112.2, R604.1}
    #   BAT_PACK     {U301.62}         ||  {J402.1, R419.1}
    # Consequences: the PMIC was off the I2C bus entirely (unconfigurable), the
    # power button reached nothing, RESETB never drove the SoC nPOR, the 32 kHz
    # output reached neither SoC nor Wi-Fi, and the battery current-sense input
    # was disconnected from its shunt. Every other sheet declares its
    # cross-sheet signals this way.
    pmic.global_nets.update({"PMIC_SCL", "PMIC_SDA", "PMIC_PWRON",
                             "SYS_RESET_N", "PMIC_CLK32K", "BAT_PACK"})

    # ---------------------------------------------------------- buck stages
    S.section("Buck converters  (SWx -> L -> rail, FBx senses the rail)",
              40.0, 40.0)
    # Per channel: a horizontal inductor from the switch node to the rail, then
    # the Cin and Cout banks below it as their own decoupling rows. Drawing the
    # caps beside the inductor puts their ref designators and the switch-node
    # label text on the same line, which is unreadable at A2.
    for i, (ch, rail, lref, cin, cout, iamp) in enumerate(BUCKS):
        x, y = BUCK_POS[i]
        sw = "SW" + ch + "_" + rail
        # Inductor vertical, switch node on top: both labels then leave the
        # part along its own axis and cannot land on the value text. The two
        # cap banks sit BELOW the inductor so their bus labels never meet the
        # FB label, which sits to the right of the rail node.
        ind = Res(S, "L", lref, "0.47uH " + iamp, x, y)
        ind.both(sw, rail)
        pmic.label(num_of["SW" + ch], sw)
        pmic.label(num_of["FB" + ch], "FB3_DIV" if ch == "3" else rail)
        # Cin and Cout side by side BELOW the inductor. Above it, the
        # switch-node label occupies the whole cell width and a cap bank up
        # there collides with it; below, both banks share one clear band.
        cout_val = "33uF" if ch in "125" else "22uF"
        S.decouple(rail, x + 4.0, y + 14.0, [cout_val] * len(cout), cout)
        S.decouple("VCC3V3_SYS", x + 36.0, y + 14.0, ["10uF"], [cin])
    S.text("L = 0.47uH / 4A on BUCK1/2/5, 0.47uH / 3A on BUCK3/4. Cin 10uF,"
           " Cout 33uF (BUCK1/2/5) or 22uF (BUCK3/4).", 40.0, 186.0,
           size=1.016, italic=True)
    S.text("The SWx-Cin loop is the only high-di/dt loop on this sheet: keep"
           " it under 10 mm^2 and off the analog side.", 40.0, 190.0,
           size=1.016, italic=True)

    # BUCK3 is the only divider-set channel: 1.35 V for DDR3L from 68.1k/100k.
    divider(S, "R301", "R302", "VCC_DDR", "FB3_DIV", "GND", "68.1k 1%",
            "100k 1%", 44.0, 200.0)
    S.text("BUCK3 is divider-set, not OTP-set: 68.1k over 100k gives 1.35V for"
           " DDR3L. FB3 = FB3_DIV, never the rail.", 40.0, 220.0, size=1.016,
           italic=True)

    # ----------------------------------------------------------- LDO rails
    S.section("LDO rails  (1uF output cap at each pin)", 40.0, 232.0)
    for i, (ch, rail, cref) in enumerate(LDOS):
        x = 50.0 + (i % 3) * 70.0
        y = 246.0 + (i // 3) * 22.0
        pmic.label(num_of["LDO" + ch], rail)
        c = Res(S, "C", cref, "1uF", x, y)
        c.both(rail, "GND")
    S.text("LDO1 2.8V DVP, LDO2/3 0.9V analog+PMU, LDO4 3.0V acodec,"
           " LDO5 1.8-3.3V SD, LDO6 3.3V PMU, LDO7/8 1.8V analog+PMU,"
           " LDO9 1.8V DVP.", 40.0, 290.0, size=1.016, italic=True)
    S.text("LDO1, LDO4 and LDO9 are OFF at reset (OTP). Linux enables them;"
           " nothing on the board may depend on them at boot.", 40.0, 294.0,
           size=1.016, italic=True)

    # ------------------------------------------------------- load switches
    S.section("Load switches  (no inductor, 2.1A each)", 40.0, 304.0)
    for i, (pin, rail, cref) in enumerate(SWITCHES):
        pmic.label(num_of[pin], rail)
        c = Res(S, "C", cref, "10uF", 50.0 + i * 60.0, 318.0)
        c.both(rail, "GND")
    S.text("SWOUT1 -> VCC_3V3 (SoC 3.3V IO, 2.1A, 90 mOhm), SWOUT2 ->"
           " VCC3V3_SD (SD card, 2.1A, 100 mOhm).", 40.0, 334.0,
           size=1.016, italic=True)

    # ------------------------------------------------ control / I2C / 32k
    S.section("Control, I2C and 32k  (I2C0 address 0x20)", 40.0, 344.0)
    for name in ("SCL", "SDA", "INT", "PWRON", "SLEEP", "RESETB", "CLK32K",
                 "XIN", "XOUT"):
        pmic.label(num_of[name], NETS[name])
    it = Res(S, "R", "R311", "100k", 28.0, 364.0)
    it.both("PMIC_INT", "VCC3V3_SYS")
    sl = Res(S, "R", "R312", "100k", 108.0, 364.0)
    sl.both("PMIC_SLEEP", "VCC3V3_SYS")
    r = Res(S, "R", "R303", "100k", 44.0, 364.0)
    r.both("PMIC_PWRON", "VCC3V3_SYS")
    r = Res(S, "R", "R304", "10k", 60.0, 364.0)
    r.both("PMIC_SCL", "VCC3V3_SYS")
    r = Res(S, "R", "R305", "10k", 76.0, 364.0)
    r.both("PMIC_SDA", "VCC3V3_SYS")
    # A crystal is not a capacitor: Res(kind="C") would give it
    # Capacitor_SMD:C_0402_1005Metric, i.e. a 32.768 kHz resonator soldered to a
    # 1.0 x 0.5 mm cap land pattern -- a part that cannot be placed. Use the two
    # pin crystal symbol and its own footprint.
    Y301 = "Device:Crystal_Small"
    S.comp(Y301, "Y301", "32.768kHz", 210.0, 364.0, rot=0,
           footprint="Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm",
           description="32.768 kHz, CL 12.5 pF, RTC")
    S.pin_label(Y301, "Y301", 210.0, 364.0, 0, None, "1", "PMIC_XIN", stub=3.81)
    S.pin_label(Y301, "Y301", 210.0, 364.0, 0, None, "2", "PMIC_XOUT", stub=3.81)
    # LOAD CAPACITORS. A 32.768 kHz tuning-fork will not start reliably without
    # them, and the vendor application circuit uses 22 pF on each leg. Crystal
    # load caps are not decoupling: they must be present, not optional.
    _c1 = Res(S, "C", "C330", "22pF", 190.0, 380.0)
    _c1.both("PMIC_XIN", "GND")
    _c2 = Res(S, "C", "C331", "22pF", 210.0, 380.0)
    _c2.both("PMIC_XOUT", "GND")
    S.text("I2C0 is the PMIC bus (rk3562-rk809.dtsi: pmic@20 on &i2c0), 10k"
           " pull-ups. PWRON has a 100k pull-up: the key shorts it to GND.",
           40.0, 380.0, size=1.016, italic=True)
    S.text("32.768kHz crystal, CL 12.5pF: the RK809 RTC runs from it and drives"
           " CLK32K to the SoC's CLK_32K_IN.", 40.0, 384.0, size=1.016,
           italic=True)

    # -------------------------------------------------------- sequencing log
    S.section("Power sequencing  (OTP-fixed, not a board choice)", 250.0, 232.0)
    for i, line in enumerate((
        "seq1: BUCK1 VDD_LOGIC + LDO2 VDDA_0V9 + LDO3 VDDA0V9_PMU",
        "seq2: BUCK2 VDD_CPU + BUCK5 VCC_1V8 + LDO6/LDO7/LDO8",
        "seq3: BUCK3 VCC_DDR           -- DDR is the last analog rail up",
        "seq4: LDO5 VCCIO_SD + SWOUT1 VCC_3V3 + SWOUT2 VCC3V3_SD",
        "OFF at reset, software enables: BUCK4 VDD_GPU, LDO1, LDO4, LDO9",
        "2 ms between channels; RESETB asserts 2 ms before any rail falls.",
    )):
        S.text(line, 250.0, 240.0 + i * 4.318, size=1.016)
    S.text("Source: RK809-5 datasheet Table 4-4 (OTP sequence). Nothing here is"
           " tunable on the board.", 250.0, 270.0, size=1.016, italic=True)

    # --------------------------------------------------- VDD_NPU provenance
    S.section("VDD_NPU  (not a PMIC rail)", 250.0, 286.0)
    for i, line in enumerate((
        "The RK3562 reference design drives",
        "VDD_NPU from a pwm-regulator, not",
        "from a PMIC channel. This board",
        "shares BUCK4 (VDD_GPU, 0.81-0.99V)",
        "with VDD_NPU: identical windows, and",
        "it saves a whole buck plus inductor.",
        "GPU and NPU then cannot be scaled",
        "independently -- nothing on a 1 TOPS",
        "part whose NPU is not DVFS-critical.",
        "See docs/decisions.md D5.",
    )):
        S.text(line, 250.0, 294.0 + i * 4.318, size=1.016)
    r = Res(S, "R", "R308", "0R", 340.0, 300.0, rot=90)
    r.both("VDD_GPU", "VDD_NPU")

    # ------------------------------------------------------------- supplies
    S.section("PMIC supply inputs  (VCC3V3_SYS = external 3.3V, sheet 13)",
              340.0, 40.0)
    for name in ("VCC1", "VCC2", "VCC3", "VCC4", "VCC5", "VCC6", "VCC7",
                 "VCC8", "VCC9", "VBUCK3", "VCC_RTC"):
        pmic.label(num_of[name], NETS[name])
    S.text("VCC1..VCC9 + VCC_RTC tie to VCC3V3_SYS. VBUCK3 (pin 26) senses VCC_DDR.", 340.0, 62.0, size=1.016, italic=True)
    S.text("vcc1-supply..vcc9-supply = <&vcc3v3_sys>. This is NOT vcc3v3_pmu"
           " -- that is LDO6's own output, fed", 340.0, 66.0, size=1.016,
           italic=True)
    S.text("from these very pins; joining them would make the part"
           " self-starting.", 340.0, 70.0, size=1.016, italic=True)
    # C331 is NOT free: the 32.768 kHz crystal's load cap on PMIC_XOUT already
    # uses it (see the 32k section above), so asking for it here gave two parts
    # the same reference and the BOM then listed C331 twice -- once as 22pF and
    # once as 10uF. Only C332 actually existed, so the "2 x 10uF bulk at
    # VCC1/VCC9" claimed on this page was really 1 x 10uF. The second bulk cap
    # is now C333, which the reference scan shows unused.
    S.decouple("VCC3V3_SYS", 340.0, 80.0, ["10uF", "10uF"], ["C332", "C333"])
    S.decouple("VCC3V3_SYS", 440.0, 80.0, ["2.2uF"], ["C327"])
    S.text("2 x 10uF bulk at VCC1/VCC9. VCC_RTC (pin 45) must be the highest"
           " voltage in the RK809:", 340.0, 104.0, size=1.016, italic=True)
    S.text("3.3V rail with 2.2uF local.", 340.0, 108.0, size=1.016,
           italic=True)

    # ------------------------------------------- gauge + auto-power-on front
    S.section("Battery gauge and auto-on  (RK809 internal coulomb counter)",
              340.0, 270.0)
    for name in ("BATDIV", "SNSP", "SNSN", "VDC"):
        pmic.label(num_of[name], NETS[name])
    # GNDREF (pin 47) and EP (pin 69) are in NETS but were never applied: they
    # are the part's analog ground reference and its exposed pad, and a PMIC
    # with either floating has no defined return. Found by verify_project's
    # "pins never in any net" check, not by anything visual.
    for name in ("GNDREF", "EP"):
        pmic.label(num_of[name], "GND")
    divider(S, "R306", "R307", "VBAT", "PMIC_BATDIV", "GND", "140k 1%",
            "20k 1%", 360.0, 292.0)
    cb = Res(S, "C", "C328", "100nF", 340.0, 304.0)
    cb.both("PMIC_BATDIV", "GND")
    divider(S, "R309", "R310", "VBUS_C", "PMIC_VDC", "GND", "100k", "100k",
            440.0, 292.0)
    cv = Res(S, "C", "C329", "100nF", 470.0, 304.0)
    cv.both("PMIC_VDC", "GND")
    for i, line in enumerate((
        "BATDIV 140k/20k with 100nF at the pin; the 10 mOhm pack shunt",
        "between SNSN/SNSP sits on the charger sheet. This gives 16-bit V +",
        "16-bit I + a 32-bit coulomb counter at +/-0.5% above 0.2A. The",
        "board ALSO fits a CW2015 (sheet 04) because the RK809 counters are",
        "cleared by any PMIC reset, and a pack gauge has to survive that.",
        "VDC senses VBUS through 100k/100k: VDC > 0.55V starts the PMIC",
        "140ms later, so plugging USB powers the board on. With no VBUS the",
        "PWRON key does it.",
    )):
        S.text(line, 340.0, 318.0 + i * 4.318, size=1.016)

    # ------------------------------------------------------ codec left off
    S.section("Codec: not used on this board", 340.0, 355.0)
    for name in CODEC_NC:
        pmic.nc(num_of[name])
    pmic.nc(num_of["EXT_EN"])
    for i, line in enumerate((
        "The RK809 codec, its charge pump and its headphone amplifier are all",
        "left at no-connect: the brief specifies a MAX98357A I2S amplifier and",
        "a PDM microphone, so biasing an unused analog codec only adds noise.",
        "Codec pins: I2S 14-19, analog 32-44, VREF 46, 1.8V LDO 48.",
        "EXT_EN (pin 60) enables an external HV buck; meaningless on 1S.",
    )):
        S.text(line, 340.0, 366.0 + i * 4.318, size=1.016)

    covered = set(num_of.values())
    assert covered >= set(pmic.pins), (
        "unmapped pins: %s" % sorted(set(pmic.pins) - covered))
    return S


def main():
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "RK809-5 PMIC - output rails, passives, sequencing",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "in: VCC3V3_SYS 3.3V | out: 5 buck, 9 LDO, 2 SW",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("03_pmic")
    out = os.path.join(ROOT, "kicad", PROJECT)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, SHEET), "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", os.path.join(out, SHEET))
    return 0


if __name__ == "__main__":
    sys.exit(main())