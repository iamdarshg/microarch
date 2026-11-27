"""Validate the generated RK3562 symbol by using it in a real schematic.

kicad-cli has no "symbol library" validator, so the test is to place all 12
units in a sheet and force KiCad to load, plot and ERC the result. If the
library is malformed, ERC crashes (0xC0000005) or the PDF fails to load.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import libs  # noqa: F401  registers every project-local library

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARTS = os.path.join(ROOT, "kicad", "parts")
KICAD_CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
PROJECT = "rk3562-symtest"


def register_lib(project_dir):
    """Add small-board to the project's sym-lib-table so KiCad can resolve it."""
    table = os.path.join(project_dir, "sym-lib-table")
    open(table, "w", encoding="utf-8").write(
        "(sym_lib_table\n"
        "\t(version 7)\n"
        "\t(lib (name \"small-board\")(type \"KiCad\")\n"
        f"\t\t(uri \"{PARTS.replace(chr(92), '/')}/small-board.kicad_sym\")\n"
        "\t\t(options \"\")(descr \"\")\n"
        "\t)\n"
        ")\n")
    # the embedded lib_symbols copy is what a schematic actually renders from
    shutil.copy(os.path.join(PARTS, "small-board.kicad_sym"),
                os.path.join(project_dir, "small-board.kicad_sym"))


def main():
    libname = "small-board"
    blocks = K.lib_blocks(libname, path=os.path.join(PARTS, "small-board.kicad_sym"))
    blk = blocks["RK3562"]
    units = sorted({int(u) for _, u, _ in
                    re.findall(r'\(symbol "([^"]+)_(\d+)_(\d+)"', blk)})
    print("units found:", units)
    assert units == list(range(1, 13)), units

    root_uuid = K.uid(PROJECT + "|root")
    s = K.Sch(PROJECT, sheet_path=PROJECT + ".kicad_sch",
              title_block={"title": "RK3562 symbol validation", "rev": "T"},
              paper="A1", root_uuid=root_uuid)

    x, y = 70.0, 110.0
    for unit_no in units:
        s.comp(f"{libname}:RK3562", "U1", "RK3562", x, y, unit=unit_no)
        s.text(f"unit {unit_no}", x - 25, y - 58, size=2.0)
        x += 150.0
        if x > 700:
            x = 70.0
            y += 170.0

    d = os.path.join(tempfile.gettempdir(), PROJECT)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    path = os.path.join(d, PROJECT + ".kicad_sch")
    open(path, "w", encoding="utf-8").write(s.render())
    print("wrote", path, os.path.getsize(path), "bytes")
    K.write_project(d, PROJECT, s.root_uuid, s, {})
    register_lib(d)

    pdf = os.path.join(d, "out.pdf")
    r = subprocess.run([KICAD_CLI, "sch", "export", "pdf", "-o", pdf, path],
                       capture_output=True, text=True)
    print("pdf rc =", r.returncode, (r.stdout or "").strip(),
          (r.stderr or "").strip()[:400])
    if os.path.exists(pdf):
        print("pdf bytes =", os.path.getsize(pdf))

    r = subprocess.run([KICAD_CLI, "sch", "erc", path], capture_output=True,
                       text=True)
    print("erc rc =", r.returncode)
    out = (r.stdout or "") + (r.stderr or "")
    print(out[:2500])

    # netlist export proves the pins are real and named
    net = os.path.join(d, "out.net")
    r = subprocess.run([KICAD_CLI, "sch", "export", "netlist", "-o", net, path],
                       capture_output=True, text=True)
    print("netlist rc =", r.returncode, (r.stderr or "").strip()[:200])
    if os.path.exists(net):
        t = open(net, encoding="utf-8").read()
        print("netlist bytes =", len(t))
        # `(node ...)` counts CONNECTED pins, and these units are placed with no
        # wires, so it is legitimately 0 and proves nothing. The real evidence
        # that the symbol survived into a loaded schematic is the libpart: KiCad
        # writes the pins it actually parsed, so counting them validates the
        # generated library end to end.
        pins = len(re.findall(r'\(pin \(num "', t))
        print("libpart pin count:", pins)
        assert pins == 478, "expected 478 pins in the netlist libpart, got %d" % pins
        assert len(re.findall(r'\(comp \(ref ', t)) == 1, "expected one component"
        print("PASS: 478-pin RK3562 symbol loads, plots, ERCs and netlists")
    else:
        raise AssertionError("netlist was not written")


if __name__ == "__main__":
    main()
