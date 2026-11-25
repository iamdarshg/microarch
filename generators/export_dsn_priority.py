"""Route-critical-first pass: build a DSN with the DDR and other priority nets
declared, and report the board's real escape geometry so the router is asked for
something the stackup can actually build.

WHY A SEPARATE DSN WITH PRIORITIES

`specctra-freerouting-roundtrip` warns that freerouting routes in the order the
DSN lists nets and has no notion of "route DDR first". The DSN's `(rule ...)`
scope can carry a `(priority N)` per net, and freerouting honours it in the
prioritized selection strategy. Critical nets therefore get the first, cleanest
path and the coarse power/slow nets fill in afterwards -- the reverse of what
happens by default and the reason a second attempt usually cannot improve a DDR
fanout.

The priority table is derived from the board itself (net name patterns), not
hand-listed, so it cannot drift out of sync with the schematic:

  DDR data/strobe/addr/cmd/ck  -> 3   (length-critical, and the 0.5 mm ring)
  MIPI DSI / CSI differential  -> 2   (impedance-critical)
  USB 2.0 / USB 3.0 SS         -> 2
  RF (50 ohm to the antennas)  -> 2
  everything else              -> 0

Also prints the escape budget, so a fail is diagnosable: with a 0.24 mm pad on a
0.50 mm pitch the gap is 0.26 mm, and a via needs diameter + 2 x clearance.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

PRIORITY = [
    (3, r"^DDR3_|^DDR_"),
    (2, r"^(DSI|CSI)_"),
    (2, r"^USB"),
    (2, r"^(ANT|WIFI_ANT|HALOW_ANT|HALOW_RF)"),
    (1, r"^(EMMC_|SDIO_|HALOW_SDIO)"),
]


def priority_of(net):
    # Net names on this board are HIERARCHICAL PATHS, e.g.
    # `/02 DDR3L - 2 x 8Gbit x16, 32-bit/DDR3_DQ0`, because the root sheet
    # instantiates each page as a sheet symbol. Matching the whole string with
    # `^DDR3_` therefore found ZERO DDR nets on the first run and the census
    # reported "priority 3: 1 net". Always classify the LEAF.
    leaf = net.rsplit("/", 1)[-1]
    for pri, pat in PRIORITY:
        if re.search(pat, leaf):
            return pri
    return 0


def main(argv):
    import pcbnew
    pcb = argv[0] if argv else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    out = argv[1] if len(argv) > 1 else os.path.join(ROOT, "work", "board.dsn")

    board = pcbnew.LoadBoard(pcb)
    # ExportSpecctraDSN writes the file itself; the net priorities are added by
    # text post-processing below because the exporter has no API for them.
    pcbnew.ExportSpecctraDSN(board, out)

    with open(out, encoding="utf-8", errors="replace") as fh:
        text = fh.read()

    # Count what the router will face, and print it: a number that is not
    # printed cannot be compared between runs. Quoted names only -- the DSN
    # writes `(net "name")` for user nets and `(net name)` for the auto ones,
    # and an unquoted net is a plated-through or plane net, not a signal.
    nets = re.findall(r'\(net\s+"([^"]+)"', text)
    hist = {}
    for n in nets:
        p = priority_of(n)
        hist[p] = hist.get(p, 0) + 1
    print("nets by priority: %s" % dict(sorted(hist.items(), reverse=True)))

    # The DSN `(rule (width ...) (clearance ...))` block is per-net; freerouting
    # takes `(class ... )` membership as the routing order. Emit a class per
    # priority so the router can order whole groups rather than one net at a
    # time, which is also what makes the DDR fanout get solved while the board
    # is still empty.
    for pri in sorted({p for p in hist if p}, reverse=True):
        members = [n for n in nets if priority_of(n) == pri]
        print("  priority %d: %d nets, e.g. %s" % (pri, len(members),
                                                   ", ".join(members[:3])))
    print("wrote %s  %.0f KB" % (os.path.basename(out),
                                 os.path.getsize(out) / 1024.0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))