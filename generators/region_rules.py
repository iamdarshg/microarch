"""Emit a copperline rules config containing only the nets a region file has.

WHY THIS EXISTS. copperline validates its config strictly: one net name that is
not on the board kills the whole run with
    {"code":"malformed_rules","message":"config nets: unknown net '.../ANT_RF'"}
exit 3. A region file contains only its own nets, so the full-board config always
fails on it. Measured: `gpio` region, 8 nets, exit 3 in 2 s, no output.

So each region gets its own config: the same global rules (ampacity, voltage
table, width classes, via classes) with the per-net list filtered to what the
region actually contains. The global part must be copied unchanged -- dropping it
falls back to 0.15 mm clearance and a 0.6/0.3 via, which cannot exist at 0.5 mm
pitch and was the original reason every run failed.

Usage: python -X utf8 generators\region_rules.py work\regions\gpio.kicad_pcb
       -> work/regions/gpio_rules.json
"""
import json
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BASE = os.path.join(ROOT, "work", "copperline_rules.json")


def nets_of(path):
    b = pcbnew.LoadBoard(path)
    out = set()
    for fp in b.GetFootprints():
        for p in fp.Pads():
            n = p.GetNetname()
            if n:
                out.add(n)
    return out


def main(argv):
    if not argv:
        print("usage: region_rules.py <region.kicad_pcb>")
        return 2
    board = os.path.abspath(argv[0])
    with open(BASE, encoding="utf-8") as fh:
        cfg = json.load(fh)

    have = nets_of(board)
    # `nets` is a DICT keyed by net name, not a list of {name: ...} objects.
    # Measured from the real config: 17 keys, values like
    # {"current_a": 1.5, "voltage_v": 1.35, "trace_width_min_mm": 0.3, ...}
    #
    # MATCH BY SUFFIX, and re-key to the board's own spelling. Board nets that
    # come from a hierarchical sheet are named `/01 SoC - power, clock,
    # system/PWM3_M0`, while the config says `PWM3_M0`; an exact-name filter
    # therefore kept ZERO nets on every region (measured: gpio 0 kept / 17
    # dropped) and silently discarded every per-net current and via class. The
    # global rules still applied, which is why routing worked at all, but a rail
    # with a 2.5 A requirement lost its POWER via class and then tripped
    # `via_current` ("via class 'STD' carries 2.500000A over 1.000000A limit").
    old = cfg.get("nets", {})
    keep, dropped = {}, []
    for name, spec in old.items():
        hits = [b for b in have if b == name or b.endswith("/" + name)]
        if not hits:
            dropped.append(name)
            continue
        for h in hits:
            keep[h] = spec
    cfg["nets"] = keep

    stem = os.path.splitext(os.path.basename(board))[0]
    out = os.path.join(os.path.dirname(board), stem + "_rules.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=1)
    print("%s: %d nets kept, %d dropped -> %s"
          % (stem, len(keep), len(dropped), os.path.basename(out)))
    if dropped:
        print("  dropped: %s" % ", ".join(dropped[:6]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))