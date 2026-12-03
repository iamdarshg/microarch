"""Sheet 02 -- DDR3L memory: two x16 devices on a 32-bit bus.

Circuit, decided in `docs/decisions.md` D1:

    2 x MT41K512M16VRP-107 IT:P   (8 Gbit x16, single rank, 96-ball FBGA)
    SoC DQ0..DQ15   -> U201 byte lanes 0/1   (DQS0, DQS1)
    SoC DQ16..DQ31  -> U202 byte lanes 2/3   (DQS2, DQS3)
    address/command/control shared, fly-by from the SoC
    VREF from the SoC's own DDR_VREFOUT (ball 1C9), not a divider
    DDR_RZQ: 240 R 1% to GND at each device's ZQ ball, and 240 R at the SoC
    CS1N tied high, ODT1 tied low: single rank

Two deliberate departures from "copy the reference", both recorded on the sheet:

  * The RK3562 EVB Altium project has no VTT net and no VTT regulator. VTT is
    still fitted because DDR3L's fly-by termination spec puts 34 address/cmd/ctl
    nets on a 0.675 V rail (TI SLUS812E Table 6-1: <1 A burst for this bus), and
    without it the address bus rings. It is a board-specific SI choice, so the
    sheet says so rather than implying vendor guidance.
  * Rockchip publishes no length-matching rules -- verified: zero hits for
    "matched length"/"routing guideline" in TRM Part 1, and the EVB PCB has no
    Length or MatchedLengths design rule at all; de-skew is done in-PHY. The
    targets on this sheet are therefore OUR derivation and are labelled as such.

DDR3L-1600 is the design point, not 2133: the shipped rkbin images top out at
1560 MHz for DDR3, and `ddrbin_tool_user_guide.txt` gives the RK3562 DDR3/LP3
window as 324..1056 MHz (2112 MT/s) with dedicated D3/LP3 eye-scan images.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import libs  # noqa: F401  registers every project symbol library
import nets
import ddr_ballmap
from ic_sheet import Part, Res, divider
from sch_idioms import Sheet, snap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT = "small-board"
SHEET = "02_ddr.kicad_sch"

DDR = "ddr:MT41K512M16VRP"
DDR_FP = "MT41K512M16:FBGA-96_L14.0-W8.0-R16-C6-P0.80-TL"
SOC = "small-board:RK3562"
SOC_FP = "RK3562:BGA-478_L13.9-W13.9_RK3562"

# SoC unit 5 is the 76-ball DDR3L unit.
SOC_DDR_UNIT = 5


def load_pin_names():
    import json
    p = os.path.join(ROOT, "research", "rk3562", "pin_names.json")
    return json.load(open(p, encoding="utf-8"))["names"]


def build(sch):
    S = Sheet(sch, PROJECT)
    names = load_pin_names()

    # ---------------------------------------------------------------- SoC side
    # Placed left, its pins facing right, so the buses read left-to-right into
    # the two DRAMs exactly as the fly-by topology runs on the board.
    sx, sy = 120.0, 165.0
    soc = Part(S, SOC, "U1", "RK3562", sx, sy, unit=SOC_DDR_UNIT,
               footprint=SOC_FP, description="RK3562 DDR3L controller")

    soc_pins = K.pin_units("small-board", "RK3562")[SOC_DDR_UNIT]
    soc_map = {}
    for num in soc_pins:
        nm = names[num]
        if nets.is_ground(nm):
            soc_map[num] = "GND"
        elif nets.rail_for(nm):
            soc_map[num] = nets.rail_for(nm)
        else:
            soc_map[num] = nets.pin_net(nm)
    assert len(soc_map) == 76

    # The 165 VSS/rail balls are handled as spines, not per-pin labels.
    soc_gnd = [p for p, n in soc_map.items() if n == "GND"]
    soc_vdd = [p for p, n in soc_map.items() if n == "VCC_DDR"]
    soc_sig = {p: n for p, n in soc_map.items()
               if n not in ("GND", "VCC_DDR")}
    for p in soc_sig:
        soc.label(p, soc_sig[p])
    soc.spine(soc_vdd, "VCC_DDR", dist=6.35)
    soc.spine(soc_gnd, None, dist=8.89, gnd_at_end="power:GND")

    # -------------------------------------------------------------- the DRAMs
    # All FOUR units are placed: unit 1 is the 39-ball power bank, unit 2 is
    # ADDR/CMD (35), units 3/4 are the two DQ byte-lane halves (11 + 11).
    # Placing only unit 1 was a real bug once -- 57 of 96 balls went missing
    # while the sheet still looked finished. `verify_02.py` is the guard.
    def place_ddr(ref, x, ytop, dev):
        units = K.pin_units("ddr", "MT41K512M16VRP")
        m = nets.ddr_device_nets(dev)
        rows = ((1, ytop), (2, ytop + 80.0), (3, ytop + 130.0),
                (4, ytop + 155.0))
        for unit, y in rows:
            p = Part(S, DDR, ref, "MT41K512M16VRP-107 IT:P", x, y,
                     unit=unit, footprint=DDR_FP,
                     description="8Gbit x16 DDR3L-1600, single-rank TwinDie")
            wire, nc = {}, []
            for num in p.pins:
                sig = ddr_ballmap.BALLS[num[0]][int(num[1:])]
                if sig == "NC":
                    nc.append(num)
                else:
                    assert sig in m, "%s %s has no net" % (num, sig)
                    wire[num] = m[sig]
            gnd = [q for q, n in wire.items() if n == "GND"]
            vdd = [q for q, n in wire.items() if n == "VCC_DDR"]
            for q, n in wire.items():
                if n not in ("GND", "VCC_DDR"):
                    p.label(q, n)
            for q in nc:
                p.nc(q)
            if vdd:
                p.spine(vdd, "VCC_DDR", dist=6.35)
            if gnd:
                p.spine(gnd, None, dist=8.89, gnd_at_end="power:GND")
            mapped = len(gnd) + len(vdd) + len(nc) + sum(
                1 for n in wire.values() if n not in ("GND", "VCC_DDR"))
            assert mapped == len(p.pins), "%s u%d: %d of %d" % (
                ref, unit, mapped, len(p.pins))
        return S

    place_ddr("U201", 250.0, 75.0, 0)
    place_ddr("U202", 420.0, 75.0, 1)

    # ------------------------------------------------- single-rank straps
    # CS1N high, ODT1 low. Both exist on the SoC and must not float: a floating
    # chip select on a DDR bus is a random-write generator.
    S.section("Rank 1 straps  (single-rank build)", 200.0, 330.0)
    S.series_res("DDR3_CS1N", "VCC_DDR", "10k", "R201", 210.0, 340.0)
    S.series_res("DDR3_ODT1", "GND", "10k", "R202", 235.0, 340.0)
    S.text("CS1N pulled high and ODT1 pulled low: only rank 0 is fitted.",
           200.0, 355.0, size=1.016, italic=True)
    S.text("Fit both 0R and add U203 if a second rank is ever required.",
           200.0, 359.0, size=1.016, italic=True)

    # ------------------------------------------------------------ RZQ / VREF
    # One 240 R 1% per ZQ ball, to ground, placed at the ball: the DRAM and the
    # SoC each need their own -- they are separate calibration references.
    S.section("DDR calibration and reference", 420.0, 330.0)
    for i, (ref_, net_) in enumerate((("R203", "DDR_ZQ0"),
                                      ("R204", "DDR_ZQ1"))):
        r = Res(S, "R", ref_, "240R 1%", 430.0 + i * 25.4, 340.0)
        r.both(net_, "GND")
    r = Res(S, "R", "R205", "240R 1%", 480.0, 340.0)
    r.both("DDR_RZQ", "GND")
    S.text("240R 1% at each ZQ ball. DDR_ZQ0/DDR_ZQ1 sit at the DRAMs;",
           420.0, 355.0, size=1.016, italic=True)
    S.text("DDR_RZQ sits at the SoC. VREF comes from DDR_VREFOUT (1C9).",
           420.0, 359.0, size=1.016, italic=True)

    # VREF decoupling: DDR3L spec wants 1 nF + 100 nF at each VREF pin, and the
    # reference is high-impedance so the caps go AT the ball, not at the source.
    S.decouple("DDR_VREF", 300.0, 330.0, ["100nF", "1nF", "100nF", "1nF"],
               ["C201", "C202", "C203", "C204"], pitch=11.43)
    S.text("VREF bypass: 1nF + 100nF at each DRAM VREF pin (C201/C202 at U201,",
           300.0, 352.0, size=1.016, italic=True)
    S.text("C203/C204 at U202). Keep the stub to the ball under 5 mm.",
           300.0, 356.0, size=1.016, italic=True)

    # ------------------------------------------------------------ VTT rail
    # TPS51200 sinks and sources the DDR3L termination rail; bulk lives here
    # because this is where the transient current is drawn.
    S.section("VTT termination 0.675V  (TPS51200)", 40.0, 330.0)
    vtt = Part(S, "TPS51200:TPS51200DRCR", "U203", "TPS51200DRCR",
               60.0, 348.0, footprint="TPS51200:VSON-10_L3.0-W3.0-P0.50",
               description="DDR3L VTT sink/source regulator, 2A")
    vtt.wire({
        "1": "VTT_REF",        # REFIN
        "2": "VCC_DDR",        # VLDOIN
        "3": "VTT",            # VO -- the termination rail itself
        # VOSNS is the regulator's feedback input, so it senses the rail it
        # drives. As its own net it was a one-node orphan and the regulator had
        # no feedback at all -- the TPS51200 would have run open loop.
        "5": "VTT",
        "6": "DDR_VTT_REFOUT", # buffered REFOUT, separate from REFIN
        # EN is tied to the rail it regulates: the TPS51200 must be on
        # whenever VCC_DDR is, or the CA lines have no termination at all. A
        # floating EN (its first state, as its own net VTT_EN) means the
        # regulator may never start.
        "7": "VCC_3V3",        # EN -- always on with 3V3
        "9": "VTT_PGOOD",      # open-drain, pulled up below
        "10": "VCC_3V3",       # VIN
        "4": "GND",            # PGND
        "8": "GND",            # GND
        "11": "GND",           # EPAD
    })
    divider(S, "R206", "R207", "VCC_DDR", "VTT_REF", "GND", "10k", "10k",
            130.0, 340.0)
    # PGOOD is open-drain and nobody reads it, but an open-drain output with no
    # pull-up is a floating pin on the die. 100k to 3V3 costs nothing and makes
    # the pad measurable at bring-up.
    pg = Res(S, "R", "R208", "100k", 180.0, 340.0)
    pg.both("VTT_PGOOD", "VCC_3V3")
    # TI SLUS812E §5 and Figure 7-8: bypass buffered REFOUT separately.
    refc = Res(S, "C", "C208", "100nF", 100.0, 372.0)
    refc.both("DDR_VTT_REFOUT", "GND")
    S.text("R206/R207 = 10k/10k set VTT = VDDQ/2 = 0.675V.", 40.0, 372.0,
           size=1.016, italic=True)
    # ON VTT, NOT ON VCC_DDR. These three were wired to the DDR rail, so the
    # TPS51200 drove 30 nets with no output capacitance at all -- outside its own
    # "minimum 20 uF" requirement and unstable under a CA burst.
    S.decouple("VTT", 40.0, 380.0, ["10uF", "10uF", "10uF"],
               ["C205", "C206", "C207"], pitch=11.43)
    S.text("VTT bulk: 3 x 10uF 6V3 on VO (TI SLUS812E asks for >= 20uF).",
           40.0, 402.0, size=1.016, italic=True)
    S.text("The RK3562 EVB Altium source contains no VTT rail at all; this is a",
           40.0, 406.0, size=1.016, italic=True)
    S.text("board-specific SI decision, see docs/decisions.md D4.",
           40.0, 410.0, size=1.016, italic=True)

    # ------------------------------------------------- VTT termination bank
    # Populated only for SI bring-up: 40.2 R 1% from every CA/CTL net to VTT
    # pulls the fly-by to 0.675 V, killing the undershoot that a bare DDR3L
    # point-to-point bus shows at 1600 MT/s. DNP by default (the EVB has no
    # VTT rail at all) -- see docs/decisions.md D4 for the trade.
    S.section("VTT termination bank  (fitted)",
              300.0, 330.0)
    _ca = sorted({v for v in nets.ddr_device_nets(0).values()
                  if v.startswith(("DDR3_A", "DDR3_BA", "DDR3_RAS", "DDR3_CAS",
                                   "DDR3_WEN", "DDR3_CLK", "DDR3_CKE",
                                   "DDR3_CS0", "DDR3_ODT0", "DDR3_RESET"))})
    assert len(_ca) == 28, len(_ca)
    for _i, _net in enumerate(_ca):
        _col, _row = divmod(_i, 14)
        _x = 300.0 + _col * 62.0
        _y = 344.0 + _row * 7.62
        _r = Res(S, "R", "R2%02d" % (10 + _i), "40.2R 1pct", _x, _y, rot=90)
        _r.both(_net, "VTT")
    S.text("28 x 40.2 R 1pct to VTT on A0-15, BA0-2, RASN, CASN, WEN, CLK,"
           " CKE, CS0N, ODT0, RESETN.", 300.0, 452.0, size=1.016, italic=True)
    S.text("Populated: the brief specifies the TPS51200, and a VTT regulator"
           " whose only load is its",
           300.0, 456.0, size=1.016, italic=True)
    S.text("own 30uF bulk and nothing else, which the TPS51200 handles."
           " See docs/decisions.md D4.",
           300.0, 460.0, size=1.016, italic=True)

    # --------------------------------------------------- layout targets note
    S.section("Layout targets  (ours, not vendor-published)", 420.0, 380.0)
    for i, line in enumerate((
        "DQS/DQ intra-byte skew   <= 0.5 mm, matched within each byte lane",
        "DQ groups are swappable inside a byte lane; lanes are not",
        "CLK/ADDR/CMD fly-by from U1: stub length matches U201 vs U202",
        "VTT island: no other signal crosses under the address bus",
        "ZQ resistor body within 3 mm of its ball, no via between",
        "VREF: star from DDR_VREFOUT, one branch per device",
        "Escape: 0.5 mm ring, 4 mil trace / 4 mil space on the outer four layers",
    )):
        S.text(line, 420.0, 388.0 + i * 4.318, size=1.016)
    S.text("Rockchip publishes no DDR length rules for RK3562; TRM Part 1 has",
           420.0, 424.0, size=1.016, italic=True)
    S.text("zero routing guidance and the EVB PCB has no length rules. These",
           420.0, 428.0, size=1.016, italic=True)
    S.text("numbers are derived from the 1600 MT/s UI of 625 ps.",
           420.0, 432.0, size=1.016, italic=True)
    # TI Figure 7-8: bypass the divider-driven REFIN independently (1 nF).
    # Add last so existing autogenerated ground references stay stable.
    refin_bypass = Res(S, "C", "C209", "1nF", 130.0, 372.0)
    refin_bypass.both("VTT_REF", "GND")
    return S


def main():
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "DDR3L 2 GiB - 2 x 8Gbit x16, 32-bit, single rank",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "VCC_DDR = 1.35V, VTT = 0.675V, 1600 MT/s",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    out = os.path.join(ROOT, "kicad", PROJECT)
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, SHEET), "w", encoding="utf-8").write(sch.render())
    print("wrote", os.path.join(out, SHEET))
    return 0


if __name__ == "__main__":
    sys.exit(main())
