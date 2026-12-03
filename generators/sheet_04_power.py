"""Sheet 04 -- power input: USB-C, BQ25895 charger, 3.3 V stage, fuel gauge.

WHY THIS SHEET EXISTS AND WHY IT IS ORDERED THIS WAY

Sheet 03 (RK809) needs an input rail called `VCC3V3_SYS`. Something has to make
it, because the RK809 cannot make its own input. The chain is:

    USB-C VBUS (5 V, TUSB320L negotiates the role, 2 A sink path)
        -> BQ25895 NVDC charger  ->  VSYS  3.0..4.35 V (battery-tracking)
        -> TPS63070 buck-boost   ->  VCC3V3_SYS 3.3 V
        -> RK809 (sheet 03)

Host direction (the same connector, the other role):

    VBAT 3.0..4.35 V -> BQ25895 boost -> PMID -> TPS2561 -> VBUS_HOST -> USB-C

The charger is in NVDC mode, so VSYS follows the battery (plus ~200 mV of
headroom while charging) rather than sitting at 5 V. That is why a BUCK-BOOST
is required here and a plain buck is not: a 1S Li-ion ends discharge near 3.0 V,
which is BELOW the 3.3 V the PMIC needs, and the board must keep running at the
end of the pack. `VCC3V3_SYS` therefore must never droop below ~3.2 V and the
TPS63070's 2.5..9 V output range covers it with margin at both ends.

USB-C ARCHITECTURE (the choice, and what it cost)

16-pin receptacle C165948 + TUSB320L (DRP controller, GPIO mode) + TS3USB221
mux steered by the charger's own DSEL pin. The 16-pin part already carries
DP1/DN1 AND DP2/DN2, so USB2 works in either plug orientation with no data
mux; the mux is there because BQ25895 wants D+/D- for BC1.2 detection while the
SoC wants them for USB, and DSEL tells us which.

WHY HUSB238 WAS REMOVED

HUSB238 is a USB-PD SINK. A sink advertises Rd on both CC pins permanently, so
a host can never see this board as a host -- the port can only ever be a
device. The product requirement is the opposite: one USB-C port that also
supports hubs and peripherals when nothing is plugged in to charge. TUSB320L
is a DRP (dual-role-port) controller: `PORT` is a tri-level input, and leaving
it OPEN selects DRP, so the same connector can source or sink depending on how
it is enumerated. `ADDR` is also tri-level and is left OPEN, which selects
GPIO mode and keeps the part off the PMIC I2C bus (0x20 charger, 0x62 gauge);
only the open-drain `ID` output is used, and it drives the SoC's
`USB30_OTG0_ID` ball on sheet 08.

HOST VBUS -- THE SECOND HALF OF "THE PORT CAN BE A HOST"

Supporting a hub is not only a CC-role question: a host port has to supply 5 V.
This board has no 5 V rail at all -- BQ25895 `PMID` (U402 pin 23) only ever fed
four decoupling capacitors, and its `OTG` pin was left unconnected, so boost
mode could not be turned on. Both halves are fixed on this page: `PMID` ->
TPS2561 current-limited switch -> `VBUS_HOST` -> the receptacle, and the
charger's `OTG` pin gets a real net (`CHG_OTG_EN`) that the SoC can drive.

The nominal pack is 800 mAh. Its charging specification is not verified.
R405 enables autonomous charging before software can reduce the 2048 mA
reset setting. Keep the cell disconnected until the release hold is closed.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import libs  # noqa: F401
from ic_sheet import Part, Res, divider
from sch_idioms import Sheet, snap

PROJECT = "small-board"
SHEET = "04_power.kicad_sch"

USBC = "TYPE-C-31-M-12:TYPE-C-31-M-12"
USBC_FP = "TYPE-C-31-M-12:TYPE-C-31-M-12"
# TUSB320L replaces HUSB238. See the docstring: HUSB238 is a sink and therefore
# presents Rd permanently, which makes the port permanently a device.
CC = "tusb320:TUSB320LAIRWBR"
CC_FP = "tusb320:X2QFN-12_L1.6-W1.6-P0.40-TL"
CHG = "BQ25895:BQ25895RTWR"
CHG_FP = "BQ25895:QFN-24_L4.0-W4.0-P0.50-BL-EP"
# Current-limited high-side switch that turns CHG_PMID into a real host VBUS.
PWR_SW = "tps2561:TPS2561DRCR"
PWR_SW_FP = "tps2561:VSON-10_L3.0-W3.0-P0.50-TL-EP_TPS62410DRCR"
MUX = "TS3USB221:TS3USB221RSER"
MUX_FP = "TS3USB221:UQFN-10_L2.0-W1.5-P0.40-BL"
BB = "tps63070:TPS63070RNMR"
BB_FP = "tps63070:VQFN-15_L3.0-W2.5-P0.50-BL"
GAUGE = "CW2015:CW2015CHBD"
GAUGE_FP = "CW2015:TDFN-8_L2.0-W3.0-P0.50-BL-EP"


def build(sch):
    S = Sheet(sch, PROJECT)

    # ------------------------------------------------------------- USB-C
    S.section("USB-C receptacle  (16-pin, USB2 in both orientations)", 40.0,
              32.0)
    usb = Part(S, USBC, "J401", "TYPE-C-31-M-12", 90.0, 70.0,
               footprint=USBC_FP,
               description="USB Type-C receptacle 16P, power+USB2 only")
    # The two DP/DN pairs are the SAME physical USB2 pair, one per plug
    # orientation. Naming both pins with the same net joins them, which is what
    # a human draws here: a wire between the two rows would run across the
    # stubs of the pins in between and short DP to DN (measured:
    # "USB_DP touches USB_DN near (83.82, 68.58)" when I tried it).
    #
    # VBUS is `VBUS_HOST`, not `VBUS_C`: the connector's VBUS pin is the same
    # copper in both roles, and it now has two possible drivers -- the cable
    # (through the 0R link R421 into `VBUS_C`) or this board's host switch
    # (U1202). `VBUS_C` is what the charger and the two VBUSDET dividers see, so
    # both names exist and are tied at exactly one point, R421.
    usb.wire({
        "A1B12": "GND", "B1A12": "GND",
        "A4B9": "VBUS_HOST", "B4A9": "VBUS_HOST",
        "A5": "USB_CC1", "B5": "USB_CC2",
        "A6": "USB_DP", "B6": "USB_DP",
        "A7": "USB_DN", "B7": "USB_DN",
        "1": "GND", "2": "GND", "3": "GND", "4": "GND",
    },
        # SBU1/SBU2 carry no function in a USB2-only product. No-connecting
        # them is a decision; leaving them bare looks like an oversight.
        nc=("A8", "B8"))
    S.text("DP1/DN1 and DP2/DN2 are tied by net name (one pair, two orientations).",
           40.0, 108.0, size=1.016, italic=True)
    S.text("CC1/CC2 go to the TUSB320L; SBU1/SBU2 unused and left open",
           40.0, 112.0, size=1.016, italic=True)

    # -------------------------------------------------------- TUSB320L (DRP)
    S.section("TUSB320L DRP controller  (PORT/ADDR open = dual role, GPIO mode)",
              40.0, 122.0)
    cc = Part(S, CC, "U401", "TUSB320LAIRWBR", 96.0, 158.0, footprint=CC_FP,
              description="USB Type-C DRP port controller, GPIO mode")
    cc.global_nets.update({"USB_OTG_ID"})
    # PIN BY PIN, and three of them are decisions rather than connections:
    #   1 CC1 / 2 CC2  -> the two receptacle CC pins, one each.
    #   3 PORT   OPEN  -> tri-level input: HIGH=DFP(host), OPEN=DRP, LOW=UFP.
    #                     OPEN is the whole point of the change: the port must
    #                     be able to act as a host so a hub can be plugged in.
    #   4 VBUS_DET     -> through R422 900k to VBUS. The datasheet requires the
    #                     900k in series; it is not a pull-up and it is not
    #                     optional.
    #   5 ADDR   OPEN  -> tri-level: HIGH=0x67, OPEN=GPIO mode, LOW=0x47.
    #                     GPIO mode keeps this part off the PMIC I2C bus, which
    #                     already carries the charger at 0x20 and the gauge at
    #                     0x62. Only the ID output is used.
    #   6 INT_N/OUT3, 7 SDA/OUT1, 8 SCL/OUT2 -> unused in GPIO mode. They are
    #                     non-failsafe pins, so they are left open rather than
    #                     pulled to VDD for no reason.
    #   9 ID           -> open-drain, asserted low when this port is a SOURCE.
    #                     This is the signal the SoC's USB30_OTG0_ID ball needs,
    #                     so it is a global label now instead of the old 0R-to-
    #                     GND strap on sheet 08.
    #  10 GND          -> ground.
    #  11 EN_N         -> active low, internally pulled to VDD; tied to GND so
    #                     the part is enabled.
    #  12 VDD          -> 2.7..5 V, run from VCC_3V3.
    cc.wire({
        "1": "USB_CC1", "2": "USB_CC2",
        "4": "CC_VBUS_DET",
        "9": "USB_OTG_ID",
        "10": "GND", "11": "GND", "12": "VCC_3V3",
    }, nc=("3", "5", "6", "7", "8"))
    # 900k from VBUS_HOST to VBUS_DET: the datasheet value, in series, one part.
    r = Res(S, "R", "R422", "900k 1%", 56.0, 168.0)
    r.both("VBUS_HOST", "CC_VBUS_DET")
    # ID is an open-drain output. Without a pull-up it can only ever read low,
    # so the SoC would never see "this port is a source". 100k is heavy enough
    # to lose against the output when it pulls down and light enough to be
    # irrelevant when it releases.
    r = Res(S, "R", "R426", "100k", 140.0, 168.0)
    r.both("USB_OTG_ID", "VCC_3V3")
    c = Res(S, "C", "C423", "100nF", 168.0, 168.0)
    c.both("VCC_3V3", "GND")
    S.text("PORT and ADDR are both left OPEN: PORT open = DRP (host or device),",
           40.0, 178.0, size=1.016, italic=True)
    S.text("ADDR open = GPIO mode, so no 0x67/0x47 address on the PMIC I2C bus.",
           40.0, 181.5, size=1.016, italic=True)
    S.text("VBUS_DET needs the 900k in series (datasheet, mandatory). EN_N tied low.",
           40.0, 185.0, size=1.016, italic=True)

    # ------------------------------------------------------------- charger
    S.section("BQ25895 charger  (1S, I2C 0x6A) - BATTERY TEST HOLD", 40.0,
              192.0)
    chg = Part(S, CHG, "U402", "BQ25895RTWR", 120.0, 250.0, footprint=CHG_FP,
               description="1S Li-ion NVDC charger 5A, I2C, power path")
    chg.global_nets.update({"CHG_STAT", "CHG_INT", "CHG_DSEL"})
    chg.wire({
        "1": "VBUS_C", "2": "CHG_DP", "3": "CHG_DN",
        "4": "CHG_STAT", "5": "PMIC_SCL", "6": "PMIC_SDA",
        "7": "CHG_INT", "9": "CHG_CE",
        "10": "CHG_ILIM", "11": "CHG_TS",
        "13": "VBAT", "14": "VBAT", "15": "VSYS", "16": "VSYS",
        "17": "GND", "18": "GND", "19": "SW_CHG", "20": "SW_CHG",
        "21": "CHG_BTST", "22": "CHG_REGN", "23": "CHG_PMID",
        "24": "CHG_DSEL", "25": "GND",
        # OTG (pin 8) is no longer a no-connect: it gets the net the SoC drives
        # to ask for host 5 V. See the host-switch section below.
        "8": "CHG_OTG_EN",
    },
        # QON duplicates the PWRON path. Passed as nc= so the pin gets a
        # no-connect marker instead of a label -- nc() after wire() leaves the
        # label behind and the net shows up as a one-node orphan.
        nc=("12",))
    # STAT/INT are open-drain outputs. Without a pull-up they can only ever
    # read low, so the charge-status interrupt would never be usable. 2.2k is
    # the datasheet value for the STAT LED; 10k suits INT.
    r = Res(S, "R", "R415", "2.2k", 214.0, 260.0)
    r.both("CHG_STAT", "VCC_3V3")
    r = Res(S, "R", "R416", "10k", 214.0, 274.0)
    r.both("CHG_INT", "VCC_3V3")
    # DSEL: "Connect the DSEL to a logic rail via 10-KOhm resistor. The pin is
    # normally float and pull-up by external resistor." Without it the mux
    # select floats and the USB path is undefined.
    r = Res(S, "R", "R417", "10k", 228.0, 274.0)
    r.both("CHG_DSEL", "VCC_3V3")
    # OTG (pin 8) is a digital INPUT and it is the second of the three
    # conditions for boost mode: the OTG_CONFIG register bit (set by software
    # over I2C), this pin HIGH, and no input source present on VBUS. With the
    # pin floating the charger's behaviour is undefined, so it gets a 100k
    # PULL-DOWN: host 5 V then stays off unless software deliberately drives
    # CHG_OTG_EN high, which is the safe default for a port that is normally a
    # device. The net is a global label so a SoC GPIO can drive it.
    chg.global_nets.update({"CHG_OTG_EN"})
    r = Res(S, "R", "R425", "100k", 242.0, 274.0)
    r.both("CHG_OTG_EN", "GND")
    # REG04 code 6 represents 384 mA; this is not a hardware limit.
    # Charge termination and fault handling need pack-specific validation.
    L = Res(S, "L", "L401", "2.2uH 3A", 168.0, 232.0)
    L.both("SW_CHG", "VSYS")
    for ref, val, ax in (("C401", "1uF 25V", 168.0), ("C402", "10uF 10V", 182.0),
                         ("C403", "10uF 10V", 196.0)):
        c = Res(S, "C", ref, val, ax, 250.0)
        c.both("VSYS", "GND")
    for ref, val, ax in (("C404", "47nF", 168.0), ("C405", "4.7uF", 182.0)):
        c = Res(S, "C", ref, val, ax, 236.0)
        # BQ25895 BTST is referenced to SW; REGN is bypassed to GND.
        if ref == "C404":
            c.both("CHG_BTST", "SW_CHG")
        else:
            c.both("CHG_REGN", "GND")
    for ref, val, ax in (("C406", "10uF 10V", 168.0), ("C407", "10uF 10V", 182.0),
                         ("C408", "10uF 10V", 196.0)):
        c = Res(S, "C", ref, val, ax, 264.0)
        c.both("VBAT", "GND")
    for ref, val, ax in (("C409", "10uF 10V", 168.0), ("C410", "10uF 10V", 182.0),
                         ("C411", "10uF 10V", 196.0), ("C412", "10uF 10V", 210.0)):
        c = Res(S, "C", ref, val, ax, 278.0)
        c.both("CHG_PMID", "GND")
    # ILIM: 260R gives ~1.5 A input limit (KILIM 355 typical).
    r = Res(S, "R", "R404", "260R 1%", 214.0, 232.0)
    r.both("CHG_ILIM", "GND")
    # CE: DO NOT POPULATE. This is the release hold, not an oversight.
    # BQ25895 resets with CHG_CONFIG = 1 and ICHG = 2048 mA, which is 2.56 C on
    # the 800 mAh pack the brief specifies -- and ICHG is register-only, so no
    # hardware can prevent that current once CE is low. The datasheet says of CE
    # (line 403): "The pin contains an internal pull-up to maintain default high
    # logic", and of charging (line 363): "enabled when CHG_CONFIG = 1 and CE pin
    # = Low". Leaving this position unfitted therefore holds CE high and makes
    # the dangerous state unreachable on any power-up with any firmware.
    #
    # The pads stay so a 0R can be fitted for bench work that needs charging
    # without firmware. The shipping configuration drives CE from SoC GPIO0_A3
    # (ball AF22, symbol unit 11, 3.3 V, reset state pulled up) after firmware
    # has written ICHG and ITERM; the full argument is in
    # reports/charger-release-hold.md.
    r = Res(S, "R", "R405", "10k", 214.0, 246.0)
    r.S.set_dnp("R405")
    r.both("CHG_CE", "GND")
    # TS: datasheet Fig 47 network -- REGN through RT1 to TS, TS through RT2 to
    # GND, and the cell's 10k NTC from TS to GND. THE NTC IS NOT OPTIONAL HERE:
    # with only the two fixed resistors V(TS)/V(REGN) = 30.1/35.33 = 85.2%, which
    # is above the 73.25% cold threshold, so the charger reads "too cold" and
    # suspends charging permanently. The thermistor is a 10k 1% NTC on a flying
    # lead to the pack; a 2-pin pack connector cannot carry it, which is why the
    # pad is on the board rather than in the connector.
    divider(S, "R406", "R407", "CHG_REGN", "CHG_TS", "GND", "5.23k 1%",
            "30.1k 1%", 228.0, 246.0)
    t = Res(S, "R", "R420", "10k NTC", 250.0, 246.0)
    t.both("CHG_TS", "GND")
    S.text("R420 = 10k B3435 NTC on a flying lead to the pack; without it TS "
           "reads 85% of REGN and charging never starts", 40.0, 300.0,
           size=1.016, italic=True)
    vb = Res(S, "C", "C422", "1uF 25V", 372.0, 262.0)
    vb.both("VBUS_C", "GND")
    S.text("Do not attach a cell: CE defaults on; ICHG resets to 2048 mA. Code 6 = 384 mA.",
           40.0, 292.0, size=1.016, italic=True)
    S.text("TS divider matches the datasheet BIOS network for a 10k NTC cell",
           40.0, 296.0, size=1.016, italic=True)

    # ------------------------------------------------------- host VBUS switch
    # Placed as a full-width band along the bottom-right of the page: the left
    # column below y=306 is the battery block and the right column ends at
    # y=334 with the mux notes, so this strip (y 346..400, x 250..540) is the
    # only area left that does not overlap another block's field text.
    S.section("Host VBUS  CHG_PMID -> TPS2561 -> VBUS_HOST  (2 A, host role)",
              250.0, 346.0, w=290.0)
    swp = Part(S, PWR_SW, "U1202", "TPS2561DRCR", 300.0, 378.0,
               footprint=PWR_SW_FP,
               description="dual current-limited high-side switch, 2.8 A")
    swp.global_nets.update({"VBUS_HOST", "CHG_PMID", "HOST_PWR_FLT",
                            "CHG_OTG_EN"})
    # CHANNEL 1 ONLY, and why. TPS2561 is two independent switches in one
    # package. The datasheet's own headline application (USB host port) uses
    # one channel per downstream port; paralleling the two would double the
    # current limit but it also doubles the effective Rds(on) matching risk and
    # buys nothing here, because 2 A is what a USB 3.0 host port has to supply
    # and one channel at R_ILIM=25.5k already guarantees >=2.38 A minimum.
    # So: EN1 enabled, EN2 GROUNDED so the unused half can never turn on and
    # fight OUT1 through the shared node, and OUT2/FAULT2 left open.
    #
    #  2 IN, 3 IN   -> CHG_PMID (both input pins are the same die node; the
    #                  package requires both to be connected)
    #  4 EN1        -> CHG_OTG_EN. This is the SAME net as the charger's OTG
    #                  pin, deliberately: one signal from the SoC turns on BOTH
    #                  the boost and the switch. Driving only the charger would
    #                  raise PMID with nowhere to go; driving only the switch
    #                  would put the pack on VBUS with no 5 V behind it.
    #  5 EN2        -> GND (unused channel held off)
    #  7 ILIM       -> R423 25.5k 1% to GND. I_OS(min)=63400/25.5=2486 mA,
    #                  I_OS(max)=52850/25.5=2072 mA, inside the 20k..187k
    #                  window the datasheet gives. The datasheet's own worked
    #                  example for a 2 A port is this exact value.
    #  9 OUT1       -> VBUS_HOST
    # 10 ~FAULT1    -> HOST_PWR_FLT, open drain, needs the 100k pull-up
    #  1 GND, 11 EP -> GND
    swp.wire({
        "1": "GND", "2": "CHG_PMID", "3": "CHG_PMID",
        "4": "CHG_OTG_EN", "5": "GND",
        "7": "HOST_ILIM", "9": "VBUS_HOST",
        "10": "HOST_PWR_FLT", "11": "GND",
    }, nc=("6", "8"))
    r = Res(S, "R", "R423", "25.5k 1%", 350.0, 378.0)
    r.both("HOST_ILIM", "GND")
    # FAULT1 is open drain: with no pull-up it can only ever read low, so a
    # real over-current would look like a permanent fault.
    r = Res(S, "R", "R424", "100k", 372.0, 378.0)
    r.both("HOST_PWR_FLT", "VCC_3V3")
    for ref, val, ax in (("C426", "1uF 10V", 394.0), ("C427", "10uF 10V", 416.0)):
        c = Res(S, "C", ref, val, ax, 378.0)
        c.both("VBUS_HOST", "GND")
    # The 0R that ties the two names of the same copper together. With this
    # fitted the receptacle's VBUS is both "the cable's 5 V" (VBUS_C, what the
    # charger and the dividers read) and "this board's host 5 V" (VBUS_HOST).
    # It is one resistor on purpose: it is the single point where the two
    # power sources meet, so it is the one part to remove if the sources must
    # ever be isolated, and it is a place to measure the host current.
    r = Res(S, "R", "R421", "0R", 438.0, 378.0)
    r.both("VBUS_HOST", "VBUS_C")
    S.text("ONE channel of the dual switch is used: EN1 enabled, EN2 grounded so the "
           "spare half can never conduct into OUT1.", 251.0, 391.0, size=1.016,
           italic=True)
    S.text("OUT2/FAULT2 are no-connect. R_ILIM 25.5k 1% -> I_OS = 2.07..2.49 A "
           "(the datasheet worked example for a 2 A port).", 251.0, 394.5,
           size=1.016, italic=True)
    S.text("R421 0R ties VBUS_HOST to VBUS_C at exactly one point. BQ25895 OTG and "
           "TPS2561 EN1 share CHG_OTG_EN, so one GPIO turns", 251.0, 398.0,
           size=1.016, italic=True)
    S.text("on the boost and the switch together -- and the OTG pin has a 100k "
           "pull-down, so host 5 V is off until something drives it.",
           251.0, 401.5 - 3.5, size=1.016, italic=True)

    # --------------------------------------------------------- 3.3V stage
    S.section("TPS63070 buck-boost -> VCC3V3_SYS  (the PMIC's input rail)",
              250.0, 32.0)
    bb = Part(S, BB, "U403", "TPS63070RNMR", 320.0, 82.0, footprint=BB_FP,
              description="2 A buck-boost 2..16V in, 2.5..9V out")
    bb.global_nets.update({"BB_VAUX"})
    bb.wire({
        "1": "GND", "2": "SYS_PG", "3": "BB_VAUX", "4": "GND",
        "5": "BB_FB",
        # FB2 is a voltage-scaling INPUT on the adjustable part: "A high level
        # on this pin enables a transistor which pulls pin FB2 to GND."
        # Floating is undefined, so it is grounded -- no runtime voltage change.
        "6": "GND", "7": "VCC3V3_SYS",
        "9": "BB_L2", "10": "GND", "11": "BB_L1",
        # EN tied to VSYS: the 3V3 stage must come up whenever power is
        # present, because the PMIC on sheet 03 is powered from its output.
        "12": "VSYS", "14": "VSYS", "15": "GND",
    })
    # TPS63070 datasheet Table 5: exact recommended 1.5 uH power inductor.
    # This land pattern is not an in-place replacement for the old 0805 PCB.
    L = Res(S, "L", "L402", "1.5uH XFL4020-152MEC", 268.0, 82.0,
            footprint="tps63070:Coilcraft_XFL4020")
    L.both("BB_L1", "BB_L2")
    for ref, val, ax in (("C413", "10uF 10V", 268.0), ("C414", "10uF 10V", 282.0)):
        c = Res(S, "C", ref, val, ax, 110.0)
        c.both("VSYS", "GND")
    for ref, val, ax in (("C415", "22uF 10V", 296.0), ("C416", "22uF 10V", 310.0),
                         ("C417", "22uF 10V", 324.0), ("C418", "10uF 10V", 338.0)):
        c = Res(S, "C", ref, val, ax, 110.0)
        c.both("VCC3V3_SYS", "GND")
    c = Res(S, "C", "C419", "100nF", 268.0, 124.0)
    c.both("BB_VAUX", "GND")
    # Feedback: Vout = 0.8V * (1 + R1/R2). For 3.3 V, R1/R2 = 3.125.
    # 250k / 80.6k = 3.102 -> 3.28 V, inside +/-1% of target with 1% parts.
    divider(S, "R408", "R409", "VCC3V3_SYS", "BB_FB", "GND", "250k 1%",
            "80.6k 1%", 352.0, 82.0)
    # PGOOD is open-drain, so it needs a pull-up; show it as a real signal
    # (a front-panel LED is the one thing a board this size can do with it).
    r = Res(S, "R", "R418", "10k", 366.0, 96.0)
    r.both("SYS_PG", "VCC3V3_SYS")
    S.text("Vout = 0.8V x (1 + 250k/80.6k) = 3.28 V ; 2 A rating covers the PMIC",
           250.0, 148.0, size=1.016, italic=True)
    S.text("plus SoC IO. FB2/VSEL grounded = fixed divider, no runtime change.",
           250.0, 152.0, size=1.016, italic=True)

    # ------------------------------------------------------- fuel gauge
    S.section("CW2015 fuel gauge  (I2C 0x62, no sense resistor)", 250.0, 176.0)
    fg = Part(S, GAUGE, "U404", "CW2015CHBD", 320.0, 212.0,
              footprint=GAUGE_FP, description="I2C fuel gauge, 3% SOC")
    fg.wire({
        "1": "FG_CTG", "2": "FG_CELL", "3": "VCC_3V3", "4": "GND",
        "5": "FG_ALRT", "6": "FG_QSTRT", "7": "PMIC_SCL", "8": "PMIC_SDA",
        "9": "GND",
    })
    r = Res(S, "R", "R410", "470R", 262.0, 200.0)
    r.both("FG_CELL", "FG_CTG")
    c = Res(S, "C", "C420", "100nF", 262.0, 214.0)
    c.both("FG_CTG", "GND")
    c = Res(S, "C", "C421", "1uF", 262.0, 228.0)
    c.both("VCC_3V3", "GND")
    for ref, x in (("R411", 352.0), ("R412", 366.0)):
        r = Res(S, "R", ref, "4.7k", x, 200.0)
        r.both("PMIC_SCL" if ref == "R411" else "PMIC_SDA", "VCC_3V3")
    S.text("VCELL via 470R+100nF; QSTRT tied high at power-up per datasheet",
           250.0, 240.0, size=1.016, italic=True)
    # ALRT is open-drain: without a pull-up it can only ever read low, so the
    # SOC-low interrupt would never clear. QSTRT must be taken high once after
    # power-up to start the first conversion; tying it to VDD is the quiet
    # alternative to driving it from a GPIO we do not have.
    r = Res(S, "R", "R413", "10k", 352.0, 214.0)
    r.both("FG_ALRT", "VCC_3V3")
    r = Res(S, "R", "R414", "10k", 366.0, 228.0)
    r.both("FG_QSTRT", "VCC_3V3")

    # ------------------------------------------------------------ USB mux
    S.section("USB2 mux  (DSEL picks: charger BC1.2 detect vs SoC USB)", 250.0,
              268.0)
    # Channel assignment, verified against the TS3USB221 pinout rather than
    # assumed: 1D+/1D- is channel 1, 2D+/2D- is channel 2, and S=low connects
    # D+/- to channel 1. The RECEPTACLE therefore goes on channel 1 and the
    # CHARGER on channel 2, so the default (S low, DSEL floating high) gives
    # the SoC the receptacle and a BC1.2 detection pulls S low only while it
    # runs. Getting this backwards leaves the SoC permanently disconnected,
    # which is what the first draft did.
    mux = Part(S, MUX, "U405", "TS3USB221RSER", 320.0, 306.0,
               footprint=MUX_FP, description="USB2 2:1 mux, 1.1GHz")
    mux.global_nets.update({"SOC_USB_DP", "SOC_USB_DN"})
    mux.wire({
        # CHANNEL 1 IS THE CHARGER, AND OE IS TIED LOW. The previous wiring put
        # DSEL on BOTH ~OE and S, which cannot work: idle means DSEL floats high,
        # so ~OE would be high and the switch disabled -- the SoC would never see
        # the connector and Maskrom would be dead. It is also impossible for the
        # charger to reach the port, because the charger sits on channel 2 which
        # needs S high, while detection (DSEL low) forces S low.
        #
        # The truth table that does work: ~OE permanently enabled, S driven by
        # DSEL, and the CHARGER on channel 1. DSEL low (BC1.2 detection running,
        # or MaxCharge latched) -> S low -> channel 1 -> the charger owns D+/D-.
        # DSEL floats high (any other source, or no detection) -> S high ->
        # channel 2 -> the SoC owns D+/D-. That is exactly the DSEL contract.
        "1": "CHG_DP", "2": "CHG_DN",
        "3": "SOC_USB_DP", "4": "SOC_USB_DN",
        "5": "GND", "6": "GND", "7": "USB_DN", "8": "USB_DP",
        "9": "CHG_DSEL", "10": "VCC_3V3",
    })
    S.text("~OE tied low; S = DSEL. Ch1 = CHARGER, ch2 = SoC, common = receptacle.",
           250.0, 330.0, size=1.016, italic=True)
    S.text("DSEL high (idle) -> SoC sees the port; DSEL low (BC1.2) -> charger does.",
           250.0, 334.0, size=1.016, italic=True)

    # ------------------------------------------------------------ battery
    S.section("Battery and system power", 40.0, 306.0)
    bt = Part(S, "B2B-PH-SM4-TB:B2B-PH-SM4-TB", "J402", "BAT", 100.0, 336.0,
              footprint="B2B-PH-SM4-TB:B2B-PH-SM4-TB",
              description="JST PH 2-pin battery connector")
    bt.global_nets.update({"BAT_PACK"})
    bt.wire({"1": "BAT_PACK", "2": "GND", "3": "GND", "4": "GND"})
    # Pack current shunt for the RK809's internal coulomb counter. Sheet 03's
    # BATDIV divider and this pair are one measurement chain, and without the
    # shunt the RK809's SNSP/SNSN inputs float: PMIC_SNSP/PMIC_SNSN were the
    # two one-node orphans the project verifier reported. 10 mOhm 1% matches
    # the RK809 datasheet's range (-5.625..+5.625 A on a 16-bit ADC).
    # The shunt sits IN the pack current path: connector -> BAT_PACK -> shunt
    # -> VBAT -> charger. The RK809 senses across it (SNSP on the pack side,
    # SNSN on the system side), which is why those two balls are the same nets
    # as the two ends of the resistor rather than separate sense wires.
    _sh = Part(S, "Device:R_Small", "R419", "10m 1%", 60.0, 356.0,
               footprint="Resistor_SMD:R_0805_2012Metric",
               description="pack current shunt, RK809 coulomb counter")
    _sh.global_nets.update({"BAT_PACK", "VBAT"})
    _sh.wire({"1": "BAT_PACK", "2": "VBAT"})
    btn = Part(S, "TS-1187A:TS-1187A-B-A-B", "SW401", "PWR", 152.0, 336.0,
               footprint="TS-1187A:SW-4P_L4.5-W4.5",
               description="tact switch, PWRON")
    btn.wire({"1": "PMIC_PWRON", "2": "GND", "3": "GND", "4": "PMIC_PWRON"})
    S.text("Holding PWRON low enters the RK809 power-on sequence; the RK809 has",
           40.0, 356.0, size=1.016, italic=True)
    S.text("no dedicated reset pin, so a long hold is the recovery path.",
           40.0, 360.0, size=1.016, italic=True)

    sch.assert_no_foreign("04_power")


def _pair(S, part, a, b):
    """Short two receptacle pins that are the same physical contact."""
    ax, ay = part.at(a)
    bx, by = part.at(b)
    return (ax, ay, bx, by)


def main():
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "Power input - USB-C, charger, 3V3 stage",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "USB-C 5V -> BQ25895 -> VSYS -> TPS63070 -> VCC3V3_SYS",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("04_power")
    out = os.path.join(ROOT, "kicad", PROJECT)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, SHEET), "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", os.path.join(out, SHEET))
    return 0


if __name__ == "__main__":
    sys.exit(main())
