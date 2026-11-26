"""List the nets in a region file, and whether the shared rules config covers
any of them.

WHY: `region_rules.py` reports "0 nets kept" for several regions, and the
difference between "the region genuinely owns no rail" and "the name matching is
broken again" is exactly what needs checking before launching ten routers. The
config can only carry per-net rules for nets the file actually contains.

Usage: python -X utf8 generators\\region_nets.py work\\regions\\gpio.kicad_pcb
"""
import json
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def main(argv):
    if not argv:
        print("usage: region_nets.py <region.kicad_pcb>")
        return 2
    path = argv[0]
    b = pcbnew.LoadBoard(path)
    nets = {}
    for fp in b.GetFootprints():
        for p in fp.Pads():
            n = p.GetNetname()
            if n:
                nets[n] = nets.get(n, 0) + 1

    cfg = json.load(open(os.path.join(ROOT, "work", "copperline_rules.json"),
                        encoding="utf-8"))
    global_keys = [k for k in cfg if k != "nets"]
    conf_names = list(cfg.get("nets", {}))

    print("%s: %d nets, %d footprints"
          % (os.path.basename(path), len(nets), len(list(b.GetFootprints()))))
    print("global rule keys carried into every region: %s" % ", ".join(global_keys))
    print("nets (pad count, per-net rule in config?):")
    for n in sorted(nets, key=lambda k: -nets[k]):
        covered = "yes" if any(n == c or n.endswith("/" + c) for c in conf_names) else "-"
        print("  %-52s %3d  %s" % (n[-52:], nets[n], covered))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))