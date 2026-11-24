"""Which ball carries which GPIO? Answers the assignment questions.

The RK3562 datasheet multiplexes every pin, and the chosen primary name in
`pin_names.json` deliberately drops the GPIO alias (a schematic that prints
`VO_LCDC_D22/RGMII_TXD0_M0/UART6_CTSN_M1/SPI1_MOSI_M0/GPIO4_A2_d` is unreadable).
But the GPIO alias is exactly what a control signal needs, so this dumps it.

Usage:
    python -X utf8 generators/gpios.py            # every ball with a GPIO
    python -X utf8 generators/gpios.py GPIO0_B    # one port
    python -X utf8 generators/gpios.py AE17 D3    # specific balls
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BALLS = os.path.join(ROOT, "research", "rk3562", "ball_map.json")

GPIO_RE = re.compile(r"GPIO(\d)_([A-D])(\d)(?:_(\w+))?")


def load():
    with open(BALLS, encoding="utf-8") as fh:
        data = json.load(fh)
    rows = data["balls"] if isinstance(data, dict) and "balls" in data else data
    out = {}
    for b in rows:
        ball = b.get("ball")
        pin = b.get("pin") or ""
        m = GPIO_RE.search(pin)
        if m:
            port, grp, bit, pulls = m.groups()
            name = "GPIO%s_%s%s" % (port, grp, bit)
            out[ball] = (name, pulls or "", pin)
    return out


def main(argv):
    g = load()
    if not argv:
        for ball, (name, pulls, pin) in sorted(g.items(),
                                              key=lambda kv: kv[1][0]):
            print("%-6s %-10s %-4s %s" % (ball, name, pulls, pin[:60]))
        print("\n%d balls carry a GPIO alias" % len(g))
        return 0
    for a in argv:
        if a.upper().startswith("GPIO"):
            hits = [k for k, v in g.items() if v[0].startswith(a.upper())]
            for ball in sorted(hits):
                print("%-6s %-10s %-4s %s" % (ball, g[ball][0], g[ball][1],
                                              g[ball][2][:60]))
        else:
            if a in g:
                print("%-6s %-10s %-4s %s" % (a, g[a][0], g[a][1],
                                              g[a][2][:70]))
            else:
                print("%-6s no GPIO alias" % a)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
