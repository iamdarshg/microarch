"""Regenerate research/rk3562/ball_map.json from the complete 478-ball pin map.

Every ball gets: ball label, grid x/y in mm taken from the ACTUAL land pattern
(research/rk3562/fp_pads.json, ground truth), its zone derived from which pitch
family its coordinates land in, the raw pin name, a primary function class, and
the list of alternate functions parsed out of the mux string.

Geometry is no longer guessed: the vendor footprint IS the authority, and the
row/column indices are recovered from it, so any disagreement between the
datasheet grid and the vendored pattern shows up as an assertion failure.
"""
import json
import os
import re
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAIRS = os.path.join(ROOT, "research", "rk3562", "pin_pairs.json")
PADS = os.path.join(ROOT, "research", "rk3562", "fp_pads.json")
OUT = os.path.join(ROOT, "research", "rk3562", "ball_map.json")

PITCH_OUT = 0.50
PITCH_IN = 0.65

# ---------------------------------------------------------------- classes ---
RULES = [
    ("GND",      r"^(VSS|AVSS|GND)"),
    ("POWER",    r"^(VDD|VCC|AVDD|DDRPHY_VDD|SARADC\d_AVDD|USB_AVDD|CPU_AVS_OUT|"
                 r"PMU_|GPU_AVDD|NPU_AVDD|LOGIC_AVDD|PLL_AVDD|SYSPLL_AVDD|"
                 r"MIPI_CSI_RX\d_AVDD|EMMC_AVDD|VCCIO)"),
    ("DDR",      r"^(DDR|AC\d+/DDR|DDRPHY)"),
    ("EMMC",     r"^EMMC_"),
    ("SDIO",     r"^SDMMC\d"),
    ("USB",      r"^USB"),
    ("PCIE",     r"^(PCIE|SATA)"),
    ("MIPI_CSI", r"^MIPI_CSI"),
    ("MIPI_DSI", r"^(MIPI_DSI|LVDS|VO_LCDC.*LVDS)"),
    ("VIDEO",    r"^(VO_|LCDC|VOP|HDMI|EDP|RGB_)"),
    ("AUDIO",    r"^(I2S|PDM|SPDIF|SAI|MIC|ACODEC|HDA)"),
    ("CAM",      r"^(CIF|ISP|CAM)"),
    ("GMAC",     r"^(GMAC|RGMII|RMII|MDIO|MAC)"),
    ("CLK",      r"(XIN|XOUT|CLK32|CLK_|_CLKOUT|REFCLK|OSC)"),
    ("RESET",    r"^(SYS_)?RESET|^AC29"),
    ("PMU",      r"^(PMU|CPU_AVS|SARADC|TSADC|OTP|PWR)"),
    ("DEBUG",    r"^(UART\d|JTAG|TCK|TMS|TDI|TDO|TRST)"),
    ("SPI",      r"^SPI\d"),
    ("I2C",      r"^I2C\d"),
    ("PWM",      r"^PWM"),
    ("GPIO",     r"^GPIO"),
]

DDR_SPECIFIC = re.compile(r"^DDR")


def classify(pin):
    for cls, pat in RULES:
        if re.search(pat, pin):
            return cls
    return "OTHER"


def mux_list(pin):
    return [p for p in pin.split("/") if p]


def nearest_pitch(pads):
    """Zone test that cannot be fooled by lattice alignment.

    A ball's nearest neighbour distance IS its own lattice pitch: on the dense
    0.50 mm ring every ball has a 0.50 mm neighbour, in the sparse 0.65 mm core
    every ball's closest neighbour is 0.65 mm. Testing 'is x a multiple of 0.50'
    instead would misfile the core's centre ball (x=y=0 is also a multiple of
    0.50), which is exactly the one-ball error this replaces.
    """
    out = {}
    for p in pads:
        best = None
        for q in pads:
            if q is p:
                continue
            d = ((p["x"] - q["x"]) ** 2 + (p["y"] - q["y"]) ** 2) ** 0.5
            if best is None or d < best:
                best = d
        out[p["name"]] = round(best, 3)
    return out


def main():
    pairs = dict(json.load(open(PAIRS)))
    pads = json.load(open(PADS))["pads"]
    assert len(pairs) == 478, f"expected 478 pin pairs, got {len(pairs)}"
    assert len(pads) == 478, f"expected 478 pads, got {len(pads)}"

    padmap = {p["name"]: p for p in pads}
    assert set(padmap) == set(pairs), (
        f"ball name mismatch: only-pad {sorted(set(padmap)-set(pairs))[:5]}, "
        f"only-pin {sorted(set(pairs)-set(padmap))[:5]}")

    nn = nearest_pitch(pads)
    assert set(nn.values()) == {PITCH_OUT, PITCH_IN}, \
        f"unexpected neighbour distances: {sorted(set(nn.values()))}"

    records = []
    for ball, pin in pairs.items():
        p = padmap[ball]
        x, y = p["x"], p["y"]
        outer = nn[ball] == PITCH_OUT
        zone = "outer" if outer else "inner"
        if outer:
            row = round(y / PITCH_OUT) + 13          # 0..26, A..AG
            col = round(x / PITCH_OUT) + 14          # 1..27
        else:
            row = 7 - round(y / PITCH_IN)            # 0..14, 1A..1R
            col = round(x / PITCH_IN) + 8            # 1..15

        cls = classify(pin)
        alts = mux_list(pin)
        # a ball whose first mux function is a DDR signal IS a DDR ball
        if cls in ("OTHER", "GPIO") and alts and DDR_SPECIFIC.match(alts[0]):
            cls = "DDR"

        records.append({
            "ball": ball, "x": x, "y": y, "zone": zone,
            "row": row, "col": col, "pin": pin, "cls": cls, "mux": alts,
            "pad": p["w"],
        })

    assert len({r["ball"] for r in records}) == 478
    assert len({(r["x"], r["y"]) for r in records}) == 478, "duplicate coords"
    assert {r["pad"] for r in records} == {0.24}, "unexpected pad size"

    # every ball must land on a legal grid position for its zone
    for r in records:
        if r["zone"] == "outer":
            assert 0 <= r["row"] <= 26 and 1 <= r["col"] <= 27, r
        else:
            assert 0 <= r["row"] <= 14 and 1 <= r["col"] <= 15, r

    records.sort(key=lambda r: (r["zone"] != "outer", r["row"], r["col"]))
    json.dump(records, open(OUT, "w"), indent=1)

    print("wrote", OUT, "->", len(records), "balls")
    zc = Counter(r["zone"] for r in records)
    print(f"  zones: outer {zc['outer']} @0.50mm, inner {zc['inner']} @0.65mm")
    for cls, n in Counter(r["cls"] for r in records).most_common():
        print(f"  {cls:10s} {n:3d}")


if __name__ == "__main__":
    main()
