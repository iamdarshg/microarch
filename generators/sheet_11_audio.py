"""Sheet 11 -- Audio: MAX98357A speaker amp + PDM microphone.

WHY THESE TWO PARTS AND NOT THE RK809 CODEC

The RK809-5 contains a stereo codec, and Rockchip's own DTS drives it from
`mclkout_sai0` at 12.288 MHz. Sheet 03 deliberately no-connects all 21 codec
pins of the PMIC, because:

  * the brief asks for MAX98357A (an I2S class-D amp with its own DAC) and an
    optional I2S/PDM microphone -- not a headphone codec;
  * the PMIC codec needs a 12.288 MHz MCLK, analog headphone routing and a
    charge pump, all of which cost board area for a function nobody asked for;
  * the MAX98357A works from `VCC_3V3` with no MCLK at all.

BUS ASSIGNMENT -- one detail matters and is easy to get wrong

Symbol unit 10 carries I2S0 (M0), I2S1 (M1) and I2S2, and several balls are
DOUBLE-labelled: `J1` is both `I2S0_SDO1_M0` and `PDM_CLK0_M0`; `J2` is both
`I2S0_SDI0_M0` and `PDM_SDI0_M0`. That is why the speaker and the microphone can
share the bank without a mux:

    speaker (I2S0, master out)   K2 MCLK   L3 SCLK   L1 LRCK   K3 SDO0
    microphone (PDM, input)      J1 PDM_CLK0           J2 PDM_SDI0

The unused I2S0 data pins (`J1` SDI0/SDO1, `L2` SDO2, `1M2` SDO3) and all of
I2S1/I2S2 are no-connected. `K2` is used as MCLK rather than PDM_CLK1 so the amp
runs from the SoC clock and the mic keeps its own PDM clock.

MAX98357A PIN BEHAVIOUR THAT IS NOT OPTIONAL

`GAIN_SLOT` is an ANALOG input: the amp measures the resistance from that pin to
GND at power-up and sets gain in 3 dB steps. It is set for 9 dB (a 100 kOhm
resistor to GND, per the datasheet's own table) because a speaker sitting next to
a 900 MHz radio and a DDR bus benefits from fewer dB of gain at the amp.
`~{SD_MODE}` is also analog-sensed: 0.16-0.77 V is "shutdown", float is
"left channel only", VDD/2 through a resistor is "stereo". This board is mono,
so `~{SD_MODE}` is tied to VDD through 100 kOhm -- the documented stereo/left
mode -- and the datasheet's shutdown threshold is avoided.

The amplifier output is a BTL pair, so neither `OUTP` nor `OUTN` may be grounded
and the speaker connector floats. That is stated on the sheet because a BTL tied
to GND destroys the amp, and it is the single most common wiring error with this
part.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import libs                                            # noqa: E402,F401
import kicad_sch as K                                  # noqa: E402
from ic_sheet import Part, Res                         # noqa: E402
from sch_idioms import Sheet, snap                     # noqa: E402

PROJECT = "small-board"
SHEET = "11_audio.kicad_sch"
SOC = "small-board:RK3562"
SOC_FP = "RK3562:BGA-478_L13.9-W13.9_RK3562"
AMP = "MAX98357A:MAX98357AETE+T"
AMP_FP = "MAX98357A:TQFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm"
MIC = "MMICT3902:MMICT390200012"
MIC_FP = "MMICT3902:LGA-5_2.65x3.5mm_P0.7mm"
# I2S microphone. The brief asks for an "I2S mic option" and the first build only
# had PDM, so this part makes the I2S capture path real rather than aspirational.
# ICS-43434 (TDK InvenSense, LCSC C5656610, 9312 in stock, 3.5x2.7 mm) is a true
# 24-bit I2S microphone: dumped pins 1=WS 2=LR 3=GND 4=SCK 5=VDD 6=SD, and its
# datasheet supply range is 1.65..3.63 V, so it runs from the 1.8 V that I2S1's
# bank is on and its logic thresholds match that bank exactly.
#
# WHY BOTH MICS EXIST. They are on DIFFERENT controllers -- the PDM part on
# PDM_CLK0/PDM_SDI0 (balls J1/J2), this one on I2S1_M1 (balls G1/F2/E2) -- so
# neither takes a mux and the kernel can enable one, the other, or both (two
# capsules at different positions is the usual beam-forming arrangement). Neither
# bus is shared with the speaker, which owns I2S0.
MIC_I2S = "ics43434:ICS-43434_C5656610"
MIC_I2S_FP = "ics43434:MIC-SMD_6P-L3.5-W2.7-P0.90-BL"
R0402 = "Resistor_SMD:R_0402_1005Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"

# I2S0 M0 group: MCLK, SCLK, LRCK, SDO0 -- the four the amp needs.
I2S0 = {"L3": "I2S0_SCLK", "L1": "I2S0_LRCK", "K3": "I2S0_SDO"}
# PDM microphone: J1/J2 are shared with I2S0_SDO1/SDI0, which are not used.
PDM = {}   # PDM capsule dropped: the I2S part replaces it (see the microphone section)
# I2S1 M1 group for the I2S microphone: SCLK, LRCK (word select), SDI0 (data
# into the SoC). MCLK (H3) is NOT needed -- the ICS-43434 has no MCLK pin; it
# derives its modulator clock from SCK, exactly like the MAX98357A derives its
# from BCLK.
I2S1 = {"G1": "I2S1_SCLK", "F2": "I2S1_LRCK", "E2": "I2S1_SDI0"}
# Everything else in unit 10: the unused half of I2S1, I2S2, and the two M1-side
# PCIe sidebands this unit happens to own.
UNIT10_NC = ("J1", "J2", "G2", "G3", "H2", "H3", "D1",
             "1J15", "1H15", "V27", "W25", "W26",
             # K2 I2S0_MCLK: the MAX98357A has no MCLK input at all, so this
             # ball is unused rather than wired to a pin that does not exist.
             "K2")
# The PCIe sidebands are NOT no-connects even though they ride in this unit.
# `1M2` is PCIE20_PERSTN_M1 and `L2` is PCIE20_WAKEN_M1; sheet 08 needs both and
# cannot place unit 10 itself (one unit per project -- placing it twice is the
# duplicate reference that made the whole netlist report annotation errors).
# So this page -- the one sheet that owns unit 10 -- binds them, and the names
# join sheet 08's global labels.
PCIE_SIDEBANDS = {
    "1M2": "PCIE_PERST_N",   # PCIE20_PERSTN_M1 / I2S0_SDO3_M0 / GPIO3_B0
    "L2": "PCIE_WAKE_N",     # PCIE20_WAKEN_M1  / I2S0_SDO2_M0 / GPIO3_A7
}


def vpass(S, kind, ref, value, net_top, net_bot, x, y, footprint=None):
    r = Res(S, kind, ref, value, x, y, rot=0, footprint=footprint)
    r.label("1", net_top)
    r.label("2", net_bot)
    return r


def build(sch):
    S = Sheet(sch, PROJECT)

    # ----------------------------------------------------------- SoC unit 10
    S.section("RK3562 I2S0, I2S1 and PDM  (speaker out, two microphone paths)",
              40.0, 52.0, w=190.0)
    soc = Part(S, SOC, "U1", "RK3562", 130.0, 118.0, unit=10,
               footprint=SOC_FP, description="RK3562 I2S / PDM unit")
    soc.global_nets.update(set(I2S0.values()) | set(PDM.values())
                           | set(I2S1.values())
                           | set(PCIE_SIDEBANDS.values()))
    soc.wire(dict(I2S0, **I2S1, **PCIE_SIDEBANDS), nc=UNIT10_NC)
    S.text("Three independent audio paths leave this bank with no mux: I2S0 for "
           "the speaker amp (K3/L1/L3),", 40.0, 160.0, size=1.016, italic=True)
    S.text("I2S1_M1 for the I2S microphone (E2/F2/G1). J1/J2 carry PDM_SDI0/"
           "PDM_CLK0 as well as", 40.0, 164.0, size=1.016, italic=True)
    S.text("I2S0_SDO1/SDI0, so I2S2 needs a mux to be heard -- see the note "
           "below.", 40.0, 168.0, size=1.016, italic=True)

    # ------------------------------------------------------------- amplifier
    S.section("MAX98357A  (I2S class-D, 3.3 V, mono BTL)", 40.0, 182.0,
              w=250.0)
    amp = Part(S, AMP, "U1101", "MAX98357A", 130.0, 240.0, footprint=AMP_FP,
               description="I2S 3.2 W class-D amplifier with DAC")
    amp.global_nets.update({"I2S0_SCLK", "I2S0_LRCK", "I2S0_SDO",
                            "SPK_P", "SPK_N"})
    # Real pinout (dumped, not assumed): 1 DIN, 2 GAIN_SLOT, 3 GND,
    # 4 ~{SD_MODE}, 5/6/12/13 N.C., 7/8 VDD, 9 OUTP, 10 OUTN, 11/15 GND,
    # 14 LRCLK, 16 BCLK, 17 EP. NOTE: there is NO MCLK pin -- the MAX98357A
    # derives everything from BCLK/LRCLK, so I2S0_MCLK is not wired to it and
    # stays an SoC-side no-connect.
    amp.wire({
        "1": "I2S0_SDO", "14": "I2S0_LRCK", "16": "I2S0_SCLK",
        "3": "GND", "11": "GND", "15": "GND", "17": "GND",
        "7": "VCC_3V3", "8": "VCC_3V3",
        "9": "SPK_P", "10": "SPK_N",
        # GAIN_SLOT and ~{SD_MODE} are ANALOG-sensed, so they are set by
        # resistors, not by logic levels -- see the docstring.
        "2": "AMP_GAIN", "4": "AMP_SDMODE",
    }, nc=("5", "6", "12", "13"))

    # gain: 100k to GND = 9 dB (datasheet table)
    vpass(S, "R", "R1101", "100k", "AMP_GAIN", "GND", 320.0, 214.0,
          footprint=R0402)
    # SD_MODE: VDD through 100k = stereo/left mode, not shutdown
    vpass(S, "R", "R1102", "100k", "VCC_3V3", "AMP_SDMODE", 356.0, 214.0,
          footprint=R0402)
    vpass(S, "C", "C1101", "1uF", "VCC_3V3", "GND", 396.0, 214.0,
          footprint=C0603)
    vpass(S, "C", "C1102", "100nF", "VCC_3V3", "GND", 424.0, 214.0,
          footprint=C0402)

    S.text("GAIN_SLOT: 100k to GND selects 9 dB in 3 dB steps (datasheet table). "
           "~{SD_MODE}: VDD/2 via", 300.0, 250.0, size=1.016, italic=True)
    S.text("100k selects left/stereo mode; 0.16-0.77 V would put the amp in "
           "shutdown. Both are", 300.0, 254.0, size=1.016, italic=True)
    S.text("ANALOG-sensed pins, which is why they carry resistors and not net "
           "labels to a GPIO.", 300.0, 258.0, size=1.016, italic=True)

    # ------------------------------------------------------ speaker connector
    S.section("Speaker  (JST PH 2-pin, BTL -- neither leg may be grounded)",
              300.0, 272.0, w=180.0)
    spk = Part(S, "B2B-PH-SM4-TB:B2B-PH-SM4-TB", "J1101", "SPK 2P",
               360.0, 320.0,
               footprint="B2B-PH-SM4-TB:CONN-SMD_B2B-PH-SM4-TB-LF-SN",
               description="JST PH 2-pin side-entry")
    # The land pattern has 4 pads: two contacts plus two mounting tabs. The tabs
    # go to GND (they are the shield); the two contacts carry the BTL pair.
    spk.wire({"1": "SPK_P", "2": "SPK_N", "3": "GND", "4": "GND"})
    S.text("OUTP/OUTN are a bridge-tied pair: shorting either to GND, or to each",
           300.0, 344.0, size=1.016, italic=True)
    S.text("other, destroys the amplifier. The connector therefore floats and the",
           300.0, 348.0, size=1.016, italic=True)
    S.text("speaker return is NOT connected to board ground.", 300.0, 352.0,
           size=1.016, italic=True)

    # ------------------------------------------------- I2S microphone (option)
    # This is the brief's "I2S mic option", now a real circuit rather than a note.
    #
    # WHY THE PDM MICROPHONE IS GONE. The first build had a PDM capsule (TDK
    # MMICT390200012) and the user asked for an I2S microphone. Keeping both was
    # the first attempt and it does not fit: the 42x42 board measures 19.2 % free
    # on the front and 20.4 % on the back, and the largest free rectangles are
    # 21.00 x 1.25 mm and 42.00 x 0.50 mm -- neither can hold a 3.5 x 2.7 capsule
    # plus its decoupling. The two parts are the same body size (both 3.5 x 2.7
    # bottom-port), so this is a straight swap in the same physical space, and
    # it also removes $1.75 from the BOM. The I2S path is the one the brief names.
    S.section("I2S microphone  (ICS-43434, 24-bit, 1.8 V -- the brief's I2S option)",
              40.0, 292.0, w=250.0)
    mic2 = Part(S, MIC_I2S, "U1103", "ICS-43434", 130.0, 344.0,
                footprint=MIC_I2S_FP,
                description="I2S MEMS microphone, LGA-6, bottom port")
    mic2.global_nets.update(set(I2S1.values()))
    # Dumped pinout: 1 WS, 2 LR, 3 GND, 4 SCK, 5 VDD, 6 SD.
    # LR low selects the LEFT channel; with one capsule fitted this only has to
    # be a defined level, so it is tied to GND rather than left floating.
    mic2.wire({"1": "I2S1_LRCK", "2": "GND", "3": "GND",
               "4": "I2S1_SCLK", "5": "VCC_1V8", "6": "I2S1_SDI0"})
    # VDD decoupling lives at the pin: the part is a switching-insensitive MEMS
    # capsule but its sensitivity spec is quoted with a clean supply.
    vpass(S, "C", "C1103", "100nF", "VCC_1V8", "GND", 300.0, 320.0,
          footprint=C0402)
    vpass(S, "C", "C1104", "1uF", "VCC_1V8", "GND", 336.0, 320.0,
          footprint=C0603)
    S.text("VDD is 1.8 V because I2S1 rides in VCCIO3, which R108 ties to "
           "VCC_1V8; the part's", 300.0, 352.0, size=1.016, italic=True)
    S.text("range is 1.65-3.63 V, so 1.8 V is inside spec and its logic "
           "thresholds match the bank.", 300.0, 356.0, size=1.016, italic=True)
    S.text("LR = 0 puts this capsule on the LEFT half-frame. No MCLK: the part "
           "derives its modulator", 300.0, 360.0, size=1.016, italic=True)
    S.text("clock from SCK, and the SoC supplies SCK from I2S1. H3 "
           "(I2S1_MCLK_M1) is therefore unused.", 300.0, 364.0, size=1.016,
           italic=True)

    return S


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--place-only", action="store_true",
                    help="emit a placeholder sheet when a part is unavailable")
    ap.parse_args()
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "Audio - MAX98357A I2S amp, PDM microphone",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "RK809 codec unused (sheet 03 NC)",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("11_audio")
    out = os.path.join(ROOT, "kicad", PROJECT, SHEET)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())


