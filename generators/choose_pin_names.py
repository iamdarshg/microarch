"""Choose the schematic pin name for every RK3562 ball.

The datasheet pin names are multiplexed ("VO_LCDC_D22/RGMII_TXD0_M0/UART6_CTSN_M1/
SPI1_MOSI_M0/GPIO4_A2_d"). A schematic that prints all of that is unreadable and
does not look human. Real board schematics print the *one* function that ball
serves on that board.

Selection order, per ball:
  1. forced mapping for balls whose datasheet name carries no usable primary
     token (the DDR address/control balls are named "ACn/..." where ACn is only a
     ball-group id, so the DDR3 function is the real name)
  2. the DDR3 function when the ball is a DDR signal (this board is DDR3L)
  3. the first token otherwise
and every choice is written with a reason so the mapping can be audited.
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "research", "rk3562", "ball_map.json")
OUT = os.path.join(ROOT, "research", "rk3562", "pin_names.json")

# Balls whose datasheet name starts with a bare "ACn" group id: the ACn token
# carries no meaning, so the DDR3 function is the pin's identity.
DDR3_RE = re.compile(r"^DDR3_[A-Z0-9]+$")

POWER_PREFIXES = ("VDD_", "VCCIO", "AVDD", "DDRPHY_VDD", "USB_AVDD",
                  "SARADC", "PMU_VDD", "PMUIO", "SYSPLL_AVDD", "PMUPLL_AVDD",
                  "OTP_VCC", "MULTI_PHY_AVDD")


def choose(ball, pin):
    """Return (name, reason) for one ball."""
    toks = pin.split("/")

    # DDR: prefer the DDR3 function. This board is DDR3L-1600, single rank.
    ddr3 = [t for t in toks if DDR3_RE.match(t)]
    if ddr3:
        return ddr3[0], "ddr3-function"

    # A power ball's name is literally its rail; keep it.
    #
    # The rail token is NOT always first. Ball 1N9 reads
    # "MIPI_DSI_TX/LVDS_TX_AVDD_1V8" -- the bus name comes first and the supply
    # is the second token. Taking toks[0] named both DSI analog rails
    # "MIPI_DSI_TX", silently deleting two rails from the schematic and
    # colliding their names. So scan every token for a supply, not just the
    # first, and keep the most specific match.
    for t in toks:
        if t.startswith(POWER_PREFIXES) or (
                any(w in t for w in ("AVDD", "VDD", "VCC")) and "AVSS" not in t):
            return t, "power-rail"

    # Ground.
    for t in toks:
        if t.startswith(("VSS", "AVSS")):
            return t, "ground"

    # The ACn group-id-only tokens that are not DDR3 (reset, ref, etc.).
    first = toks[0]
    if re.fullmatch(r"AC\d+", first) and len(toks) > 1:
        return toks[1], "ac-group-id"

    return first, "primary-token"


def main():
    balls = json.load(open(SRC, encoding="utf-8"))
    out = {}
    reasons = {}
    for b in balls:
        name, why = choose(b["ball"], b["pin"])
        # Pin names must be unique-ish but balls sharing a power rail legitimately
        # share a name; duplicate *circuit* pin numbers are what matter, so keep
        # the ball as the pin number and only de-duplicate display names later.
        out[b["ball"]] = name
        reasons[why] = reasons.get(why, 0) + 1

    json.dump({"names": out, "reasons": reasons,
               "source": "research/rk3562/ball_map.json"},
              open(OUT, "w", encoding="utf-8"), indent=1)

    print("wrote", OUT)
    for why, n in sorted(reasons.items(), key=lambda kv: -kv[1]):
        print(f"  {why:18s} {n}")

    # sanity: no empty names, no leftover parens/quotes
    bad = {k: v for k, v in out.items() if not v or re.search(r'["()]', v)}
    assert not bad, bad
    print("all names clean")
    for probe in ("A13", "A10", "1B11", "1D4", "A1", "1G8", "1M14", "AG25"):
        print(f"  {probe:>5} -> {out[probe]}")


if __name__ == "__main__":
    main()
