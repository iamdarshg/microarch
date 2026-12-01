"""Where does each interface's pin group physically sit on the RK3562 die?

A BGA floorplan follows the pins: the DRAM must be placed against whichever
edge of the package its DQ/DQS/CA balls are on, the FPC connectors against the
MIPI edge, and so on. Guessing this from the schematic was how the board ended
up with a 10 mm gap between the SoC and its DDR.

Coordinates in research/rk3562/ball_map.json are millimetres from the package
centre, x right, y DOWN (KiCad screen sense), so "top" is the most negative y.

    python -X utf8 generators/pin_geography.py
"""
import collections
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BM = os.path.join(ROOT, "research", "rk3562", "ball_map.json")

# Which pins belong to which interface, matched on the mux list so a ball is
# counted for every function it can serve.
GROUPS = [
    ("DDR3 A (DQ0-15)", lambda m: any(p.startswith(("DDR_DQ", "DDR_DQSN",
                                                     "DDR_DQSP", "DDR_DM"))
                                      and p.endswith("_A") or
                                      p.startswith(("DDR_DQ0_", "DDR_DQ1_"))
                                      for p in m)),
    ("DDR3 B (DQ16-31)", lambda m: any("_B" in p and p.startswith(
        ("DDR_DQ", "DDR_DM")) and "DDR_DQS" not in p for p in m)),
    ("DDR CA", lambda m: any(p.startswith(("DDR_A[", "DDR_BA", "DDR_CAS",
                                           "DDR_RAS", "DDR_WE", "DDR_CKE",
                                           "DDR_CS", "DDR_CK", "DDR_ODT"))
                             for p in m)),
    ("MIPI DSI", lambda m: any("DSI" in p for p in m)),
    ("MIPI CSI", lambda m: any("CSI" in p for p in m)),
    ("eMMC/NAND", lambda m: any("NAND" in p or "EMMC" in p for p in m)),
    ("SDIO (WiFi)", lambda m: any(p.startswith("SDMMC") or "SDIO" in p
                                  for p in m)),
    ("USB2/P14", lambda m: any(p.startswith(("USB_DP", "USB_DM", "USB_OTG",
                                             "USB3")) or
                               p in ("OTG_DP", "OTG_DM") for p in m)),
    ("PCIe/USB3 SS", lambda m: any("PCIE" in p or "USB3" in p for p in m)),
]


def main():
    balls = json.load(open(BM, encoding="utf-8"))

    lo = min(b["x"] for b in balls)
    hi = max(b["x"] for b in balls)
    vt = min(b["y"] for b in balls)
    vb = max(b["y"] for b in balls)
    print("package extent  x %.2f..%.2f   y %.2f..%.2f  (13.9 mm nominal)\n"
          % (lo, hi, vt, vb))

    print("%-20s %4s %8s %8s %8s %8s  %-8s %-8s"
          % ("group", "n", "cx", "cy", "x0", "x1", "side", "quadrant"))
    print("-" * 84)
    seen = set()
    for name, test in GROUPS:
        hit = [b for b in balls if test(b.get("mux", []))]
        # A ball can match several groups; the first match claims it so the
        # counts stay honest.
        hit = [b for b in hit if b["ball"] not in seen]
        for b in hit:
            seen.add(b["ball"])
        if not hit:
            print("%-20s %4d  -- no balls matched --" % (name, 0))
            continue
        cx = sum(b["x"] for b in hit) / len(hit)
        cy = sum(b["y"] for b in hit) / len(hit)
        x0 = min(b["x"] for b in hit)
        x1 = max(b["x"] for b in hit)
        # Nearest edge by centroid distance to each side.
        sides = {"left": cx - lo, "right": hi - cx,
                 "top": cy - vt, "bottom": vb - cy}
        side = min(sides, key=sides.get)
        q = ("N" if cy < 0 else "S") + ("W" if cx < 0 else "E")
        print("%-20s %4d %8.2f %8.2f %8.2f %8.2f  %-8s %-8s"
              % (name, len(hit), cx, cy, x0, x1, side, q))

    # The DDR group as the design actually uses it: DDR3 mode, channel A and B.
    ddr = [b for b in balls if "DDR3" in " ".join(b.get("mux", []))]
    print("\n--- balls that can serve DDR3: %d ---" % len(ddr))
    xs = collections.Counter(round(b["x"], 1) for b in ddr)
    ys = collections.Counter(round(b["y"], 1) for b in ddr)
    print("most common x: %s" % xs.most_common(6))
    print("most common y: %s" % ys.most_common(6))
    print("x %.2f..%.2f   y %.2f..%.2f"
          % (min(b["x"] for b in ddr), max(b["x"] for b in ddr),
             min(b["y"] for b in ddr), max(b["y"] for b in ddr)))


if __name__ == "__main__":
    main()