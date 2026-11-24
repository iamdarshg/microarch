"""Fetch symbol + footprint + 3D for every BOM part from LCSC (via easyeda2kicad).

One master call so the whole board's CAD comes from one consistent, versioned
source instead of being hand-drawn. Parts that fail here are exactly the parts
whose land pattern we would otherwise have to invent -- which is the point of
running it: failures are information.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARTS = os.path.join(ROOT, "kicad", "parts")
os.makedirs(PARTS, exist_ok=True)

# (LCSC id, short name, why it is on the board)
WANT = [
    ("C29779896", "RK3562",        "SoC, FCCSP-478"),
    ("C2939628",  "RK809-5",       "PMIC"),
    ("C80200",    "BQ25895",       "1S charger + power path"),
    ("C34771",    "TPS51200",      "DDR VTT termination"),
    ("C499918",   "KLM8G1GETF",    "8 GB eMMC, FBGA-153"),
    ("C2831669",  "MT41K512M16",   "8 Gbit x16 DDR3L, FBGA-96"),
    ("C5248079",  "AP6256",        "Wi-Fi 5 + BT combo"),
    ("C910544",   "MAX98357A",     "I2S class-D amp"),
    ("C881838",   "CW2015",        "fuel gauge, I2C"),
    ("C165948",   "TYPE-C-31-M-12", "USB-C receptacle 16P"),
    ("C7471904",  "HUSB238",       "USB-PD sink"),
    ("C130085",   "TS3USB221",     "USB2 D+/D- mux"),
    ("C262668",   "AFC01-S22FCA", "CSI FPC 0.5mm 22P"),
    ("C262671",   "AFC01-S30FCA", "DSI FPC 0.5mm 30P"),
    ("C3171752",  "MMICT3902",     "PDM microphone"),
    ("C160352",   "B2B-PH-SM4-TB", "speaker connector"),
    ("C318884",   "TS-1187A",      "reset / recovery button"),
    ("C20623606", "37M4-XTAL",     "37.4 MHz crystal for AP6256"),
    ("C88374",    "MHF1",          "u.FL antenna connector"),
    ("C115720",   "AN1603-868",    "868 MHz HaLow antenna"),
    ("C22467615", "AIWF022",       "2.4/5 GHz FPC antenna"),
]

PY = sys.executable


def main():
    only = sys.argv[1:] or None
    results = []
    for lcsc, name, why in WANT:
        if only and lcsc not in only:
            continue
        out = os.path.join(PARTS, name + ".kicad_sym")
        cmd = [PY, "-m", "easyeda2kicad", "--lcsc_id", lcsc, "--full",
               "--output", out, "--overwrite"]
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        sym = os.path.exists(out)
        fps = []
        fpdir = os.path.join(PARTS, name + ".pretty")
        if os.path.isdir(fpdir):
            fps = [f for f in os.listdir(fpdir) if f.endswith(".kicad_mod")]
        threed = os.path.join(PARTS, name + ".3dshapes")
        models = os.listdir(threed) if os.path.isdir(threed) else []
        ok = sym and fps
        results.append({"lcsc": lcsc, "name": name, "why": why, "ok": ok,
                        "symbol": sym, "footprints": fps,
                        "models": [m for m in models if m.endswith(
                            (".step", ".wrl", ".stp"))],
                        "rc": r.returncode})
        print(f"{'OK ' if ok else 'FAIL'} {lcsc:12s} {name:16s} "
              f"sym={int(sym)} fp={len(fps)} model={len(models)} "
              f"rc={r.returncode}")
        if not ok:
            print("   ", (r.stderr or r.stdout or "")[-300:].replace("\n", " "))

    jp = os.path.join(PARTS, "parts_manifest.json")
    json.dump(results, open(jp, "w", encoding="utf-8"), indent=1)
    print(f"\n{sum(1 for r in results if r['ok'])}/{len(results)} complete"
          f" -> {jp}")


if __name__ == "__main__":
    main()
