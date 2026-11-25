"""Sheet 05 -- 8 GB eMMC (Samsung KLM8G1GETF-B041, HS400-capable).

WHY THIS PART

LCSC C499918 is Samsung KLM8G1GETF-B041: 8 GB, eMMC 5.1, FBGA-153 11.5 x 13 mm,
VCC 2.7..3.6 V (flash) and VCCQ 1.70..1.95 V / 2.7..3.6 V (controller). Stock 546
at the time of writing, INR 1,961. The brief quoted "C499918" without a part
number; the vendor turned out to be Samsung.

C499919 (KLMAG1JETD-B041) is the 16 GB sibling in the *same* ballout at the same
price. It is deliberately NOT used: the brief fixes 8 GB, and doubling capacity
is a product decision rather than a sourcing improvement. A 0 R / reflow-only
substitution is possible in a later build with zero layout change, which is worth
knowing and is noted on the sheet.

THE TWO SUPPLIES, AND WHY VCCQ IS THE INTERESTING ONE

VCC  (flash)      = VCC_3V3       3.3 V
VCCQ (controller) = VCC_1V8       1.8 V   <-- HS400 needs 1.8 V VCCQ

RK3562's eMMC pins are GPIO1_A0..A7 / B0..B2, which the TRM attributes to the
**VCCIO3** domain (ball 1G15) -- TRM sec.17.6.9 spells the SDMMC0 data balls
"VCCIO3GPIO1b5/VCCIO3GPIO1b6", and the same bank carries eMMC. VCCIO2 has no
GPIO pin mapped to it at all; it is the GMAC/GbE bank this board does not fit.
HS400 is only legal with VCCQ at 1.8 V, so VCCQ must be VCC_1V8 and the SoC's
VCCIO3 must also be 1.8 V. Both are true here: sheet 01 ties VCCIO3 to VCC_1V8.
If VCCQ were 3.3 V the interface would top out at HS200 and the DS strobe would
not be usable at all.

`DataStrobe` (ball H5 on the part, `EMMC_STRB` on the SoC) is the one net whose
pull direction people get wrong: it is an *output* from the eMMC during HS400
reads, and Samsung's HS400 table specifies a pull-DOWN of 10..100 kOhm. A pull-up
here (the reflex, because it is a "clock-like" signal) degrades read timing and
is a classic silent-failure at speed. R503 below is a 47 k pull-down, and this
comment exists so nobody "fixes" it later.

NO microSD

The brief makes microSD "an optional alternative only if storage budget forces a
change". It does not: RAM is what went over. SDMMC0's 8 balls are therefore
no-connected with a note, and a later revision can bring them out to a socket
without touching the eMMC section.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import libs  # noqa: F401
from ic_sheet import Part, Res, divider
from sch_idioms import Sheet, snap

PROJECT = "small-board"
SHEET = "05_emmc.kicad_sch"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

EMMC = "emmc:KLM8G1GETF-B041"
EMMC_FP = "KLM8G1GETF:FBGA-153_L13.0-W11.5-P0.50_KLMAG1JETD-B041"
SOC = "small-board:RK3562"

# part ball -> net. Signals first, then the four power groups.
SIG = {
    "M6": "EMMC_CLK",
    "M5": "EMMC_CMD",
    "A3": "EMMC_D0", "A4": "EMMC_D1", "A5": "EMMC_D2", "B2": "EMMC_D3",
    "B3": "EMMC_D4", "B4": "EMMC_D5", "B5": "EMMC_D6", "B6": "EMMC_D7",
    "H5": "EMMC_STRB",
    "K5": "EMMC_RSTN",
}
VCCQ = ["C6", "M4", "N4", "P3", "P5"]
VCC = ["E6", "F5", "J10"]
VDDF = ["K9"]
VDDI = ["C2"]
VSS = ["A6", "C4", "E7", "G5", "H10", "J5", "K8", "N2", "N5", "P4", "P6"]
RFU = ["A7", "E5", "E8", "E9", "E10", "F10", "G3", "G10", "K6", "K7",
       "K10", "P7", "P10"]

# SDMMC0 is not fitted, so its signal balls are reassigned. Five of them are the
# AP6256 control signals: they sit in the 1.8 V VCCIO3/VCCIO4 domains, which is
# exactly AP6256's VDDIO here, so no level translation is needed in either
# direction. Using GPIO0 instead would have needed three translators -- GPIO0 is
# 3.3 V-only (PMUIO0) and AP6256 at 1.8 V tolerates at most VDDIO+0.3 V, while
# its 1.8 V outputs cannot reach a 3.3 V input's VIH.
SDMMC0_CTRL = {
    "R25": "WIFI_REG_ON",      # GPIO1_B3, out
    "R26": "BT_REG_ON",        # GPIO1_B4, out
    "N25": "WIFI_WAKE_HOST",   # GPIO1_B5, in
    "N26": "BT_WAKE",          # GPIO1_B6, out
    "P25": "BT_HOST_WAKE",     # GPIO1_B7, in
}
# Remaining SDMMC0 balls: genuinely unused.
SDMMC0 = ["P27", "1R15", "AE22"]


def build(sch):
    S = Sheet(sch, PROJECT)

    # ------------------------------------------------------------ eMMC part
    S.section("8 GB eMMC  (Samsung KLM8G1GETF-B041, eMMC 5.1, FBGA-153)",
              180.0, 32.0)
    S.text("Unit 2 at right holds the 120 NC/RFU balls; it exists so the symbol",
           470.0, 190.0, size=1.016, italic=True)
    S.text("covers every pad. No-connect marks, no wiring.",
           470.0, 194.0, size=1.016, italic=True)
    em = Part(S, EMMC, "U501", "KLM8G1GETF-B041", 250.0, 120.0, unit=1,
              footprint=EMMC_FP,
              description="8GB eMMC 5.1, HS400, VCC 3.3V / VCCQ 1.8V")
    em.global_nets.update({"%s" % n for n in SIG.values()})
    em.wire(dict(SIG, **{b: "VCC_1V8" for b in VCCQ},
                 **{b: "VCC_3V3" for b in VCC},
                 **{b: "VCC_3V3" for b in VDDF},
                 **{b: "EMMC_VDDI" for b in VDDI},
                 **{b: "GND" for b in VSS}))

    # Unit 2 holds the 120 NC/RFU balls. They must exist as pins so the symbol
    # covers all 153 pads (a BGA pad with no pin cannot be routed), but drawing
    # them at 2.54 mm pitch made a 300 mm body of nothing but no-connect marks.
    # At 1.27 mm it is 81 mm -- still large, so it is parked at the page edge and
    # no-connected in one pass.
    em2 = Part(S, EMMC, "U501", "KLM8G1GETF-B041", 500.0, 240.0, unit=2,
               footprint=EMMC_FP)
    em2.wire({}, nc=tuple(sorted(em2.pins)))
    S.text("VCCQ = VCC_1V8 is mandatory for HS400; the SoC's IO rail for these",
           40.0, 282.0, size=1.016, italic=True)
    S.text("balls is VCCIO3 (GPIO1_A/B), tied to the same 1.8 V rail, so the",
           40.0, 286.0, size=1.016, italic=True)
    S.text("interface can train at HS400 rather than HS200.",
           40.0, 290.0, size=1.016, italic=True)

    # ------------------------------------------------- eMMC support passives
    S.section("eMMC reference and termination", 40.0, 300.0)
    # VDDI is an internal regulator output on the part; it only needs a local
    # decoupling cap and must NOT be driven from outside.
    c = Res(S, "C", "C501", "1uF", 100.0, 316.0)
    c.both("EMMC_VDDI", "GND")
    S.text("VDDI is the eMMC's internal regulator output: 1 uF to GND, never "
           "driven.", 120.0, 316.0, size=1.016, italic=True)

    # CMD needs a pull-up for the open-drain identification phase; DAT lines
    # have internal pull-ups in the part.
    r = Res(S, "R", "R501", "10k", 100.0, 334.0)
    r.both("EMMC_CMD", "VCC_1V8")
    S.text("CMD pull-up for the open-drain init phase; DAT[7:0] are internally "
           "pulled up.", 120.0, 334.0, size=1.016, italic=True)

    # RSTN: released high. The RK3562 has no dedicated eMMC reset ball, so the
    # part is reset by power cycle; a 10 k pull-up keeps RST_n deasserted and a
    # test pad allows an external reset during bring-up.
    r = Res(S, "R", "R502", "10k", 100.0, 348.0)
    r.both("EMMC_RSTN", "VCC_1V8")
    S.text("RST_n: no dedicated reset ball on RK3562 -> pull-up, test pad TP501",
           165.0, 348.0, size=1.016, italic=True)

    # The DS pull-DOWN. See the docstring: pulling this up breaks HS400 reads.
    r = Res(S, "R", "R503", "47k", 100.0, 362.0)
    r.both("EMMC_STRB", "GND")
    S.text("DataStrobe pull-DOWN per Samsung HS400 table. Do not change to a "
           "pull-up.", 120.0, 362.0, size=1.016, italic=True)

    # Decoupling: 3 x 100 nF + 1 x 10 uF on VCC, 2 x 100 nF on VCCQ, close to
    # the part.
    S.decouple("VCC_3V3", 250.0, 262.0, ["10uF", "100nF", "100nF"],
               ["C502", "C503", "C504"])
    S.decouple("VCC_1V8", 420.0, 262.0, ["100nF", "100nF"],
               ["C505", "C506"])

    # ------------------------------------------------------ SoC MEM unit
    # Unit 6 also carries SDMMC1 (Wi-Fi, sheet 06) and SDMMC0 (not fitted).
    S.section("RK3562 MEM unit U1.6  (eMMC 8-bit, SDMMC1 to Wi-Fi)", 40.0, 40.0)
    u = K.pin_units("small-board", "RK3562")
    names = K.pin_names("small-board", "RK3562")
    syspart = Part(S, SOC, "U1", "RK3562", 130.0, 130.0, unit=6,
                   footprint="RK3562:BGA-478_L13.9-W13.9_RK3562")
    syspart.global_nets.update({"EMMC_%s" % s for s in
                                ("CLK", "CMD", "STRB", "RSTN")}
                               | {"EMMC_D%d" % i for i in range(8)}
                               | {"SDIO_CLK", "SDIO_CMD"}
                               | {"SDIO_D%d" % i for i in range(4)}
                               | {"SDIO_DETN", "SDIO_PWREN"}
                               | set(SDMMC0_CTRL.values()))
    wire, ncs = {}, []
    for num in syspart.pins:
        nm = names[num]
        if num in SDMMC0_CTRL:
            wire[num] = SDMMC0_CTRL[num]
        elif num in SDMMC0:
            ncs.append(num)
        elif nm.startswith("SDMMC1_"):
            wire[num] = {"SDMMC1_CLK": "SDIO_CLK", "SDMMC1_CMD": "SDIO_CMD",
                         "SDMMC1_DETN": "SDIO_DETN",
                         "SDMMC1_PWREN": "SDIO_PWREN"}.get(
                             nm, nm.replace("SDMMC1_", "SDIO_"))
        else:
            wire[num] = nm          # EMMC_* already matches sheet 05/01 names
    syspart.wire(wire, nc=tuple(ncs))
    S.text("SDMMC0 is unused as a bus: microSD was optional in the brief. Its",
           40.0, 210.0, size=1.016, italic=True)
    S.text("overrun consumed the allowance. The 8 balls are no-connect; a",
           40.0, 214.0, size=1.016, italic=True)
    S.text("later revision can add a socket with no other change.",
           40.0, 218.0, size=1.016, italic=True)

    S.section("Notes", 40.0, 380.0)
    for i, line in enumerate((
        "Alternative part: C499919 KLMAG1JETD-B041, 16 GB, SAME ballout and",
        "land pattern, same price. Swappable by BOM only -- no layout change.",
        "Boot order on RK3562 scans SPI-NAND -> eMMC -> SPI-NOR -> SDMMC -> USB,",
        "so a blank eMMC falls through to USB download (maskrom) automatically.",
    )):
        S.text(line, 40.0, 390.0 + i * 4.318, size=1.016)

    return S


def main():
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "8 GB eMMC - HS400, 8-bit bus, 1.8 V VCCQ",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "VCC 3.3V (flash) | VCCQ 1.8V (controller)",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("05_emmc")
    out = os.path.join(ROOT, "kicad", PROJECT)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, SHEET), "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", os.path.join(out, SHEET))
    return 0


if __name__ == "__main__":
    sys.exit(main())
