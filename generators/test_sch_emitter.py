"""Smoke test the schematic emitter: build a tiny sheet, then let KiCad judge it.

The test is only meaningful if KiCad actually parses the file, so the assertion is
`kicad-cli sch export pdf` exiting 0 and producing a non-trivial PDF. A file that
merely looks like sexp but that KiCad rejects is worthless.
"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

KICAD_CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"


def build(outdir: str):
    root_uuid = K.uid("smoketest|root")
    s = K.Sch("smoketest", "", root_uuid=root_uuid,
              title_block={"title": "Emitter smoke test", "date": "2026-11-25",
                           "rev": "A", "company": "small-board"})

    # --- a 3V3 / GND divider, drawn the way a person would draw it ---------
    s.text("Power divider", 25.4, 20.32, size=2.0, bold=True)

    r1x, r1y = 63.5, 38.1
    s.comp("Device:R_Small", "R1", "10k", r1x, r1y,
           footprint="Resistor_SMD:R_0402_1005Metric",
           description="Resistor, small symbol",
           fields={"LCSC": ("C25744", True)})
    p1 = s.pin("Device:R_Small", r1x, r1y, 0, None, "1")   # top
    p2 = s.pin("Device:R_Small", r1x, r1y, 0, None, "2")   # bottom

    s.comp("Device:R_Small", "R2", "10k", r1x, r1y + 12.7,
           footprint="Resistor_SMD:R_0402_1005Metric",
           description="Resistor, small symbol")
    p3 = s.pin("Device:R_Small", r1x, r1y + 12.7, 0, None, "1")
    p4 = s.pin("Device:R_Small", r1x, r1y + 12.7, 0, None, "2")

    # wire R1.2 -> R2.1, with a tapped output label
    s.wire(p2[0], p2[1], p3[0], p3[1])
    tapy = (p2[1] + p3[1]) / 2
    s.wire(p2[0], tapy, p2[0] + 12.7, tapy)
    s.junction(p2[0], tapy)
    s.label("VREF_DIV", p2[0] + 12.7, tapy)

    # top of divider to +3V3, bottom to GND
    s.pwr("+3V3", p1[0], p1[1] - 5.08)
    s.wire(p1[0], p1[1] - 5.08, p1[0], p1[1])
    s.gnd(p4[0], p4[1] + 5.08)
    s.wire(p4[0], p4[1], p4[0], p4[1] + 5.08)

    # --- a decoupling cap and an unconnected pin ---------------------------
    cx, cy = 101.6, 38.1
    s.comp("Device:C_Small", "C1", "100nF", cx, cy,
           footprint="Capacitor_SMD:C_0402_1005Metric",
           description="Unpolarized capacitor, small symbol")
    c1 = s.pin("Device:C_Small", cx, cy, 0, None, "1")
    c2 = s.pin("Device:C_Small", cx, cy, 0, None, "2")
    s.pwr("+3V3", c1[0], c1[1] - 5.08)
    s.wire(c1[0], c1[1] - 5.08, c1[0], c1[1])
    s.gnd(c2[0], c2[1] + 5.08)
    s.wire(c2[0], c2[1], c2[0], c2[1] + 5.08)

    # note text + a drawn box, to exercise polyline and rectangle
    s.rect(88.9, 27.94, 116.84, 55.88, dash=True)
    s.text("decoupling\nstays close to the pin", 90.17, 58.42, size=1.27)

    s.no_connect(127, 38.1)

    return s, root_uuid


def main():
    d = tempfile.mkdtemp(prefix="schsmoke-")
    s, root_uuid = build(d)
    K.write_project(d, "smoketest", root_uuid, s, {})
    sch = os.path.join(d, "smoketest.kicad_sch")
    print("wrote", sch, os.path.getsize(sch), "bytes")

    pdf = os.path.join(d, "out.pdf")
    r = subprocess.run([KICAD_CLI, "sch", "export", "pdf", "--output", pdf, sch],
                       capture_output=True, text=True)
    print("kicad-cli rc =", r.returncode)
    if r.stdout.strip():
        print("stdout:", r.stdout.strip()[:2000])
    if r.stderr.strip():
        print("stderr:", r.stderr.strip()[:2000])
    ok = r.returncode == 0 and os.path.exists(pdf) and os.path.getsize(pdf) > 1000
    if ok:
        print(f"PASS  pdf = {os.path.getsize(pdf)} bytes")
    else:
        print("FAIL")
    # also run ERC so we learn the connectivity story early
    erc = os.path.join(d, "erc.rpt")
    r2 = subprocess.run([KICAD_CLI, "sch", "erc", "--output", erc, "--severity-all",
                         sch], capture_output=True, text=True)
    print("erc rc =", r2.returncode)
    if os.path.exists(erc):
        txt = open(erc, encoding="utf-8", errors="replace").read()
        print(txt[:3000])
    print("DIR", d)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
