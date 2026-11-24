"""Place all four units of each DDR3L symbol on sheet 02.

Why: `verify_02.py` showed U201/U202 with only 39 nodes each out of 96 balls.
Cause: `Part(...)` defaults to `unit=1`, and unit 1 of `MT41K512M16VRP` is the
39-ball POWER unit, so the ADDR/CMD (35) and both DQ units (11+11) were simply
never placed. Every DDR signal net therefore had exactly one node (the SoC
side) and the bus was 57/96 unconnected while the sheet *looked* complete --
exactly the class of silent failure the netlist gate exists to catch.

This rewrite places all four units per device in a readable column and wires
each unit's own pins, so the whole 96-ball device is present.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "sheet_02_ddr.py")

OLD_START = "    # -------------------------------------------------------------- the DRAMs"
OLD_END = "    # ------------------------------------------------- single-rank straps"

NEW = '''    # -------------------------------------------------------------- the DRAMs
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

'''

def main():
    with open(SRC, encoding="utf-8") as fh:
        src = fh.read()
    if "place_ddr(" in src:
        print("already rewritten, nothing to do")
        return
    i = src.index(OLD_START)
    j = src.index(OLD_END)
    assert i < j
    head, tail = src[:i], src[j:]
    # Drop the now-unused d1x/d2x references further down? They are local to the
    # removed block only, so nothing else needs patching.
    src = head + NEW + tail
    with open(SRC, "w", encoding="utf-8") as fh:
        fh.write(src)
    print("sheet_02_ddr.py: all four DDR units placed")


if __name__ == "__main__":
    main()