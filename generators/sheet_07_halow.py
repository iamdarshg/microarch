"""Sheet 07 -- 802.11ah (HaLow) module, Heltec HT-HC01 V2 (Morse Micro MM6108).

WHY THIS MODULE

The brief names the Taixin TXW8301 (LCSC C9900047589), which returns stock 0 and
has no obtainable datasheet -- the vendor pages are login-gated. `research/
halow/findings.md` established that the only verified, buyable, priced 802.11ah
module is this one: $11.90 direct from Heltec, 38-pad 1.27 mm castellations,
18.5 x 14 x 2.6 mm, hand- and reflow-solderable. Its price premium over the
brief's ~450 INR figure is ~307 INR, inside the 500 INR contingency the lead
authorised.

The decisive technical reason, though, is not price: the MM6108 vendor driver
(`morse_driver`) ships a **Rockchip** SPI bring-up workaround (`MORSE_SPI_RK3288`)
and the mainline `morsemicro/mm81x` driver covers SDIO + USB. No other candidate
has anything comparable, so this is the module with a real Linux path on an
RK3562.

WHY SPI AND NOT SDIO

SDIO is point-to-point. SDMMC1 is fully consumed by the AP6256 (sheet 06) and
SDMMC0's balls were reassigned to that module's 1.8 V control signals (sheet 01),
so no SDIO host is left. HT-HC01 puts SDIO *and* SPI on the same five pads, so
the bus choice is a wiring decision, not a different part:

  PAD_18 SDIO_CLK -> SPI_SCK      PAD_17 SDIO_D0 -> SPI_MISO
  PAD_21 SDIO_CMD -> SPI_MOSI     PAD_22 SDIO_D3 -> SPI_CS
  PAD_16 SDIO_D1  -> SPI_INT      PAD_23 SDIO_D2 -> unused in SPI mode

The datasheet's own caveat is worth quoting because it sets the expectation:
"Standard SPI can achieve up to 25 Mbps at 50 MHz but this will reduce
significantly if there is no DMA support." 25 Mbps is still ~6x the 802.11ah PHY
rate (1 MHz channel, 4 Mbps MCS10), so SPI is not the bottleneck.

VDD_FEM IS ON 3.3 V, AND THAT COSTS 6 dB

The rated 27 dBm output requires VDD_FEM = 5 V. This board has 5 V only while a
USB-C cable is attached (VBUS), so VDD_FEM is tied to VCC_3V3 and the module
delivers roughly 21 dBm instead. That is a deliberate, documented trade: a
dedicated 3.3 -> 5 V boost to run an intermittent PA is ~0.30 USD of BOM plus a
switching node next to a 900 MHz radio. R701 is a 0 R to VCC_3V3 with a DNP
position that can be reworked to a 5 V rail if the link budget ever needs it.

ANTENNA

PAD_38 is a bare RF pad with no connector on the module. It goes through a 100 pF
DC block into a pi network whose shunt elements are DNP, then to a U.FL. The
cabled 868/915 MHz antenna mates the U.FL, so there is no board-level antenna and
no keep-out to argue about. The pi pads exist so the match can be tuned on a VNA
without a board spin -- the reference design has the same three unpopulated
positions (C2, C3, R4).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import libs  # noqa: F401
from ic_sheet import Part, Res
from sch_idioms import Sheet, snap

PROJECT = "small-board"
SHEET = "07_halow.kicad_sch"

HALOW = "HT-HC01-V2:HT-HC01-V2"
HALOW_FP = "HT-HC01-V2:HT-HC01-V2"
MHF = "MHF1:U.FL-R-SMT-1"
MHF_FP = "MHF1:UFL-SMT-1.5x1.5mm"

C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
R0402 = "Resistor_SMD:R_0402_1005Metric"
L0805 = "Inductor_SMD:L_0805_2012Metric"

GND_PINS = ("1", "2", "3", "12", "20", "26", "31", "37")

# The five SPI lines plus the three control pins carry nets that leave this
# sheet for the SoC on sheet 01, so every one of them must be a GLOBAL label.
NET = {
    "1": "GND", "2": "GND", "3": "GND", "12": "GND",
    "20": "GND", "26": "GND", "31": "GND", "37": "GND",
    "19": "VCC_3V3",          # VDD_IO
    "25": "HALOW_VBAT",       # VBAT, ferrite-filtered 3V3
    "32": "HALOW_FEM_SEL",    # VDD_FEM via R701 from the 3.3 V rail note
    # SPI (the same pads are SDIO on the other bus mode)
    "18": "HALOW_SCK",
    "17": "HALOW_MISO",
    "21": "HALOW_MOSI",
    "22": "HALOW_CSN",
    "16": "HALOW_IRQ",        # SPI_INT, open-drain output
    "23": "HALOW_D2_PD",      # SDIO_D2, unused in SPI mode -> 10k pull-down
    # control
    "35": "HALOW_RESET_N",
    "36": "HALOW_WAKE",
    "34": "HALOW_BUSY",       # module output: power-save handshake
    # JTAG: the datasheet insists on 10k pull-DOWNS, not pull-ups
    "4": "HALOW_JTAG_TCK", "5": "HALOW_JTAG_TDI",
    "7": "HALOW_JTAG_TMS", "8": "HALOW_JTAG_TRST_N",
    "9": "HALOW_JTAG_TDO",
    # every unused digital pin must be pulled low to stop VDDIO leakage
    "13": "HALOW_GPIO_PD", "14": "HALOW_GPIO_PD", "15": "HALOW_GPIO_PD",
    "24": "HALOW_GPIO_PD", "27": "HALOW_GPIO_PD", "28": "HALOW_GPIO_PD",
    "29": "HALOW_GPIO_PD", "30": "HALOW_GPIO_PD", "33": "HALOW_GPIO_PD",
    "38": "HALOW_ANT_RF",
}
GLOBAL = {"HALOW_SCK", "HALOW_MISO", "HALOW_MOSI", "HALOW_CSN",
          "HALOW_IRQ", "HALOW_BUSY", "HALOW_RESET_N", "HALOW_WAKE"}

NC = ("6", "10", "11")


def vpass(S, kind, ref, value, net_top, net_bot, x, y, footprint=None):
    """Vertical two-pin part: net on top, net at the bottom.

    Horizontal passives on a generated sheet are unreadable -- a 0402 body is
    ~1 mm and each net label is 8-15 mm, so neighbours print over each other.
    """
    r = Res(S, kind, ref, value, x, y, rot=0, footprint=footprint)
    r.label("1", net_top)
    r.label("2", net_bot)
    return r


def build(sch):
    S = Sheet(sch, PROJECT)
    # ERC power flags for this sheet's two internally-generated rails. Both are
    # real: HALOW_VBAT is on the far side of ferrite FB701 and HALOW_FEM_SEL on
    # the far side of R701, so neither net has a power_out pin on it even though
    # both are genuinely driven. KiCad's PWR_FLAG is the shipped idiom for that.
    for _i, (_net, _why) in enumerate((
            ("HALOW_VBAT", "VCC_3V3 through FB701"),
            ("HALOW_FEM_SEL", "VCC_3V3 through R701 0R"))):
        _fx = snap(40.0 + _i * 30.0)
        _fy = snap(380.0)
        S.pwr_flag(_net, _fx, _fy, rot=90)
        S.wire(_fx, _fy, _fx, snap(_fy + 2.54))
        S.global_label(_net, _fx, snap(_fy + 2.54), rot=90, shape="input",
                       justify="left")
        S.text(_why, snap(_fx - 2.0), snap(_fy + 20.0), size=0.9, italic=True)

    # ----------------------------------------------------------- the module
    S.section("802.11ah HaLow  (Heltec HT-HC01 V2, Morse Micro MM6108, SPI)",
              44.0, 52.0, w=200.0)
    hw = Part(S, HALOW, "U701", "HT-HC01 V2", 150.0, 138.0,
              footprint=HALOW_FP,
              description="802.11ah module, 863-870/902-928 MHz, 38-pad 1.27mm")
    hw.global_nets.update(GLOBAL)

    # Eight GND pads in one contiguous run on the left edge: the proven spine
    # idiom (see Part.spine). Eight individual ground symbols at 2.54 mm pitch
    # print eight overlapping triangles, and a bottom-edge row cannot hide its
    # pin captions in KiCad 9.
    gnd_pads = [n for n, nm in K.pin_names(hw.libname, hw.name).items()
                if nm == "GND"]
    netmap = {k: v for k, v in NET.items() if k not in gnd_pads}
    hw.wire(netmap, nc=NC, skip=gnd_pads)
    hw.spine(gnd_pads, None, dist=6.35, gnd_at_end="power:GND", tag="GND")
    S.text("GPIO13/14/15/24/27/28/29/30/33 and the five JTAG pads all go to",
           44.0, 208.0, size=1.016, italic=True)
    S.text("10k pull-downs, as the datasheet requires -- pull-ups here raise",
           44.0, 212.0, size=1.016, italic=True)
    S.text("VDDIO leakage instead of preventing it.", 44.0, 216.0, size=1.016,
           italic=True)
    S.text("PAD_23 (SDIO_D2) is unused in SPI mode and is pulled down with the",
           44.0, 224.0, size=1.016, italic=True)
    S.text("GPIO bank rather than left floating.", 44.0, 228.0, size=1.016,
           italic=True)

    # ----------------------------------------------------------- SPI section
    S.section("SPI host interface  (25 Mbps max, 3.3 V)", 44.0, 240.0, w=200.0)
    # Pull-ups: the reference design fits ~11 x 10 k, and the datasheet calls
    # for 10k..100k on the bus. SPI_INT is open-drain so it genuinely needs one;
    # the driven lines get theirs for idle-state definition at reset.
    for net, ref, x in (("HALOW_SCK", "R711", 66.0),
                        ("HALOW_MOSI", "R712", 106.0),
                        ("HALOW_CSN", "R713", 146.0),
                        ("HALOW_IRQ", "R714", 186.0)):
        vpass(S, "R", ref, "10k", "VCC_3V3", net, x, 276.0, footprint=R0402)
    S.text("10k pull-ups on SCK/MOSI/CS and on SPI_INT (open-drain). MISO is",
           44.0, 300.0, size=1.016, italic=True)
    S.text("driven by the module in SPI mode, so it needs no pull-up.",
           44.0, 304.0, size=1.016, italic=True)

    # The bus itself is six net labels at the module plus these series options.
    # SDIO and SPI share pads, so keeping 0 R positions here means the SDIO-vs-
    # SPI decision stays a BOM variant if a second SDIO host ever appears.
    S.text("SDIO-vs-SPI is a BOM variant on the same footprint: PAD_18/17/21/22",
           44.0, 316.0, size=1.016, italic=True)
    S.text("carry CLK/D0/CMD/D3 in SDIO mode and SCK/MISO/MOSI/CS in SPI mode.",
           44.0, 320.0, size=1.016, italic=True)
    S.text("No series resistors are fitted: at 25 Mbps the pads are not needed,",
           44.0, 328.0, size=1.016, italic=True)
    S.text("and the reference design fits plain 10k pull-ups only.",
           44.0, 332.0, size=1.016, italic=True)

    # -------------------------------------------------------- module supply
    S.section("Module supply  (VBAT 3.3 V, VDD_FEM traded to 3.3 V)", 268.0,
              52.0, w=310.0)
    vpass(S, "FB", "FB701", "60R 3A", "VCC_3V3", "HALOW_VBAT", 284.0, 84.0,
          footprint=L0805)
    for ref, val, x in (("C701", "10uF", 320.0), ("C702", "100nF", 348.0),
                        ("C703", "10uF", 396.0), ("C704", "100nF", 424.0),
                        ("C705", "10uF", 472.0), ("C706", "100nF", 500.0)):
        net = "HALOW_VBAT"
        if ref in ("C703", "C704"):
            net = "VCC_3V3"          # VDD_IO
        if ref in ("C705", "C706"):
            net = "HALOW_FEM_SEL"    # VDD_FEM reservoir
        vpass(S, "C", ref, val, net, "GND", x, 84.0, footprint=C0603)
    S.text("VBAT: ferrite 60 ohm / 3 A (peak 51 mA typ, 400 mA on VDD_FEM).",
           270.0, 112.0, size=1.016, italic=True)
    S.text("C703/C704 decouple VDD_IO (pin 19), which is tied to VCC_3V3.",
           270.0, 116.0, size=1.016, italic=True)
    S.text("C705/C706 sit on VDD_FEM, which is also VCC_3V3 here -- see R701.",
           270.0, 120.0, size=1.016, italic=True)

    # VDD_FEM at 3.3 V is inside the module's 3.0..5.25 V range but well below
    # the 5 V at which 27 dBm is specified. Make that a visible, reworkable
    # choice rather than a quiet one.
    vpass(S, "R", "R701", "0R", "VCC_3V3", "HALOW_FEM_SEL", 540.0, 84.0,
          footprint=R0402)
    S.text("R701: VDD_FEM on 3.3 V -> ~21 dBm, not the rated 27 dBm.",
           528.0, 112.0, size=1.016, italic=True)
    S.text("Rework this pad to a 5 V rail if the link budget demands it.",
           528.0, 116.0, size=1.016, italic=True)
    S.text("A 3V3->5V boost for an intermittent PA was judged not worth a",
           528.0, 124.0, size=1.016, italic=True)
    S.text("switching node beside a 900 MHz receiver.", 528.0, 128.0,
           size=1.016, italic=True)

    # ---------------------------------------------------------------- JTAG
    S.section("JTAG and unused-GPIO pull-downs  (datasheet requirement)",
              268.0, 140.0, w=310.0)
    jtag = (("HALOW_JTAG_TCK", "R721"), ("HALOW_JTAG_TDI", "R722"),
            ("HALOW_JTAG_TMS", "R723"), ("HALOW_JTAG_TRST_N", "R724"),
            ("HALOW_JTAG_TDO", "R725"))
    for (net, ref), x in zip(jtag, (288.0, 340.0, 392.0, 444.0, 496.0)):
        vpass(S, "R", ref, "10k", net, "GND", x, 176.0, footprint=R0402)
    for (net, ref), x in ((("HALOW_GPIO_PD", "R726"), 288.0),
                          (("HALOW_D2_PD", "R727"), 340.0)):
        vpass(S, "R", ref, "10k", net, "GND", x, 216.0, footprint=R0402)
    S.text("Five JTAG 10k pull-downs. A single 10k also covers the whole unused-",
           268.0, 196.0, size=1.016, italic=True)
    S.text("GPIO group (they share one net) and one more covers SDIO_D2.",
           268.0, 200.0, size=1.016, italic=True)
    S.text("Pulling these UP is the common mistake: the datasheet asks for down.",
           268.0, 240.0, size=1.016, italic=True)

    # ------------------------------------------------------------- antenna
    S.section("Antenna  (pi network, unpopulated shunts)", 268.0, 256.0,
              w=310.0)
    vpass(S, "C", "C707", "100pF", "HALOW_ANT_RF", "HALOW_ANT", 288.0, 292.0,
          footprint=C0402)
    vpass(S, "L", "L701", "DNP", "HALOW_ANT_RF", "GND", 340.0, 292.0,
          footprint="Inductor_SMD:L_0402_1005Metric")
    vpass(S, "C", "C708", "DNP", "HALOW_ANT", "GND", 392.0, 292.0,
          footprint=C0402)
    sch.set_dnp("L701")
    sch.set_dnp("C708")
    S.text("C707 is the 100 pF DC block from the reference design. L701 / C708",
           268.0, 316.0, size=1.016, italic=True)
    S.text("are the unpopulated shunt elements of the pi match: the pads exist",
           268.0, 320.0, size=1.016, italic=True)
    S.text("so the 50 ohm match can be trimmed on a VNA after assembly.",
           268.0, 324.0, size=1.016, italic=True)

    j = Part(S, MHF, "J701", "U.FL", 470.0, 300.0, footprint=MHF_FP,
             description="U.FL / MHF1 receptacle, 868/915 MHz antenna")
    j.wire({"1": "HALOW_ANT", "2": "GND", "3": "GND"})
    S.text("J701 takes the cabled 868/915 MHz antenna. The module has no",
           268.0, 340.0, size=1.016, italic=True)
    S.text("connector of its own, so this is the whole RF section.",
           268.0, 344.0, size=1.016, italic=True)

    # --------------------------------------------------------------- notes
    S.text("No on-module USB, no SPI flash: the MM6108 boots over this bus.",
           268.0, 366.0, size=1.016, italic=True)
    S.text("Driver: mainline morsemicro/mm81x (SDIO/USB) plus the vendor",
           268.0, 370.0, size=1.016, italic=True)
    S.text("morse_driver, which carries a Rockchip SPI workaround.",
           268.0, 374.0, size=1.016, italic=True)


def main():
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "802.11ah HaLow (HT-HC01 V2 / MM6108)",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "SPI0 host, 3.3V, U.FL antenna, 863-928MHz",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("07_halow")
    out = os.path.join(ROOT, "kicad", PROJECT)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, SHEET), "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", os.path.join(out, SHEET))
    return 0


if __name__ == "__main__":
    sys.exit(main())
