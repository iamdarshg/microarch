"""Find which construct on sheet 02 shorts VCC_DDR to GND.

KiCad's ERC only says "both VCC_DDR and GND are attached to the same items";
it does not say where. This builds the sheet in stages, exporting a netlist
after each, and reports the first stage at which the two nets merge. Reading
the netlist (not ERC) is the authority -- see docs/schematic-architecture.md.
"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import libs  # noqa: F401
import nets
import ddr_ballmap
from ic_sheet import Part, Res, divider
from sch_idioms import Sheet, snap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT = "small-board"
DDR = "ddr:MT41K512M16VRP"
DDR_FP = "MT41K512M16:FBGA-96_L14.0-W8.0-R16-C6-P0.80-TL"
SOC = "small-board:RK3562"
SOC_FP = "RK3562:BGA-478_L13.9-W13.9_RK3562"

TMP = os.path.join(tempfile.gettempdir(), "ddrshort")
os.makedirs(TMP, exist_ok=True)


def mk_project():
    """sym-lib-table + .kicad_pro so kicad-cli can resolve the libraries."""
    libs_tbl = os.path.join(TMP, "sym-lib-table")
    rows = []
    for libname in K.LOCAL_LIBS:
        path = K.LOCAL_LIBS[libname].replace("\\", "/")
        rows.append(f'  (lib (name "{libname}")(type "KiCad")'
                    f'(uri "{path}")(options "")(descr ""))')
    open(libs_tbl, "w", encoding="utf-8").write(
        "(sym_lib_table\n" + "\n".join(rows) + "\n)\n")


def netlist(path):
    out = os.path.join(TMP, "o.net")
    r = subprocess.run(["kicad-cli", "sch", "export", "netlist", path,
                        "--format", "kicadsexpr", "-o", out],
                       capture_output=True, text=True)
    if r.returncode:
        return None
    from read_netlist import load
    return load(out)


def merged(nets_):
    if nets_ is None:
        return "LOAD-FAIL"
    gnd = [k for k in nets_ if k.strip("/") == "GND"]
    vcc = [k for k in nets_ if k.strip("/") == "VCC_DDR"]
    n_gnd = sum(len(nets_[k]) for k in gnd)
    n_vcc = sum(len(nets_[k]) for k in vcc)
    verdict = "SHORTED" if (not gnd and vcc) else "ok"
    return f"{verdict:8s} GND={n_gnd:3d} VCC_DDR={n_vcc:3d}"


def stage(name, fn):
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path="/t.kicad_sch",
                title_block={"title": name, "rev": "A"},
                paper="A2", root_uuid=root_uuid)
    S = Sheet(sch, PROJECT)
    try:
        fn(S)
    except Exception as exc:  # noqa: BLE001
        print(f"{name:34s} BUILD-ERROR {exc}")
        return
    path = os.path.join(TMP, "t.kicad_sch")
    open(path, "w", encoding="utf-8").write(sch.render())
    n = netlist(path)
    print(f"{name:34s} {merged(n)}")


def soc_unit(S, which="vdd"):
    soc = Part(S, SOC, "U1", "RK3562", 120.0, 165.0, unit=5,
               footprint=SOC_FP, description="d")
    import json
    names = json.load(open(os.path.join(ROOT, "research", "rk3562",
                                        "pin_names.json"),
                           encoding="utf-8"))["names"]
    pu = K.pin_units("small-board", "RK3562")[5]
    m = {}
    for p in pu:
        nm = names[p]
        m[p] = "GND" if nets.is_ground(nm) else (nets.rail_for(nm) or nm)
    gnd = [p for p, n in m.items() if n == "GND"]
    vdd = [p for p, n in m.items() if n == "VCC_DDR"]
    sig = {p: n for p, n in m.items() if n not in ("GND", "VCC_DDR")}
    for p in sig:
        soc.label(p, sig[p])
    if which == "vdd":
        soc.spine(vdd, "VCC_DDR", dist=6.35)
    elif which == "gnd":
        soc.spine(gnd, None, dist=8.89, gnd_at_end="power:GND")
    else:
        soc.spine(vdd, "VCC_DDR", dist=6.35)
        soc.spine(gnd, None, dist=8.89, gnd_at_end="power:GND")


def ddr_part(S, dev=0):
    p = Part(S, DDR, "U201", "MT41K512M16VRP", 260.0, 110.0,
             footprint=DDR_FP, description="d")
    m = nets.ddr_device_nets(dev)
    wire = {}
    for num in p.pins:
        sig = ddr_ballmap.BALLS[num[0]][int(num[1:])]
        if sig != "NC":
            wire[num] = m[sig]
    gnd = [k for k, v in wire.items() if v == "GND"]
    vdd = [k for k, v in wire.items() if v == "VCC_DDR"]
    rest = {k: v for k, v in wire.items() if v not in ("GND", "VCC_DDR")}
    for k, v in rest.items():
        p.label(k, v)
    p.spine(vdd, "VCC_DDR", dist=6.35)
    p.spine(gnd, None, dist=8.89, gnd_at_end="power:GND")


def main():
    mk_project()
    stage("00 empty", lambda S: None)
    stage("01 soc signals only", lambda S: soc_unit(S, "sig"))
    stage("02 soc + vcc spine", lambda S: soc_unit(S, "vdd"))
    stage("03 soc + gnd spine", lambda S: soc_unit(S, "gnd"))
    stage("04 soc both spines", lambda S: soc_unit(S, "both"))
    stage("05 ddr part", lambda S: ddr_part(S))
    stage("06 straps", lambda S: (
        S.series_res("DDR3_CS1N", "VCC_DDR", "10k", "R201", 210.0, 340.0),
        S.series_res("DDR3_ODT1", "GND", "10k", "R202", 235.0, 340.0)))
    stage("07 zq res", lambda S: [
        r.both(n, "GND") for r, n in (("R203", "DDR_ZQ0"),
                                      ("R204", "DDR_ZQ1"))
        for r in [Res(S, "R", r, "240R", 430.0, 340.0)]])
    stage("08 vref bank", lambda S: S.decouple(
        "DDR_VREF", 300.0, 330.0, ["100nF", "1nF", "100nF", "1nF"],
        ["C201", "C202", "C203", "C204"], pitch=11.43))
    stage("09 vtt part", lambda S: Part(
        S, "TPS51200:TPS51200DRCR", "U203", "x", 60.0, 348.0).wire({
            "1": "VTT_REF", "2": "VCC_DDR", "3": "VTT", "5": "VTT_SENSE",
            "6": "VTT_REF", "7": "VTT_EN", "9": "VTT_PGOOD",
            "10": "VCC_3V3", "4": "GND", "8": "GND", "11": "GND"}))
    stage("10 vtt divider", lambda S: divider(
        S, "R206", "R207", "VCC_DDR", "VTT_REF", "GND", "10k", "10k",
        130.0, 340.0))
    stage("11 vcc_ddr bank", lambda S: S.decouple(
        "VCC_DDR", 40.0, 380.0, ["10uF", "10uF", "10uF"],
        ["C205", "C206", "C207"], pitch=11.43))
    return 0


if __name__ == "__main__":
    sys.exit(main())
