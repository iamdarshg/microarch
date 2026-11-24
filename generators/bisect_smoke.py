"""Bisect the smoke sheet: same build steps, but write a file after each step.

Each stage adds one element kind on top of the previous, so the first failing
stage names the offending construct.
"""
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

KICAD_CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"


def check(tag, s, d):
    root = K.uid("bisect|root")
    path = os.path.join(d, tag + ".kicad_sch")
    open(path, "w", encoding="utf-8").write(s.render())
    pdf = os.path.join(d, tag + ".pdf")
    r = subprocess.run([KICAD_CLI, "sch", "export", "pdf", "--output", pdf, path],
                       capture_output=True, text=True)
    ok = r.returncode == 0
    print(f"{'PASS' if ok else 'FAIL'}  {tag}  ({len(s.parts)} elements)")
    if not ok:
        print("      ", (r.stderr or r.stdout).strip()[:600])
        # dump the last element added, which is the likely culprit
        print("      last element tail:")
        print("      " + s.parts[-1][-600:].replace("\n", "\n      "))
    return ok


def main():
    d = tempfile.mkdtemp(prefix="bisect2-")
    root_uuid = K.uid("bisect|root")

    s = K.Sch("bisect2", "", root_uuid=root_uuid)
    assert check("00_empty", s, d)

    s.use("Device:R_Small")
    assert check("01_use", s, d)

    s.comp("Device:R_Small", "R1", "10k", 63.5, 38.1,
           footprint="Resistor_SMD:R_0402_1005Metric",
           description="Resistor, small symbol")
    assert check("02_comp", s, d)

    p1 = s.pin("Device:R_Small", 63.5, 38.1, 0, None, "1")
    p2 = s.pin("Device:R_Small", 63.5, 38.1, 0, None, "2")
    print("       pins at", p1, p2)
    assert check("03_pinlookup", s, d)

    s.wire(p1[0], p1[1], p1[0], p1[1] - 5.08)
    assert check("04_wire", s, d)

    s.pwr("+3V3", p1[0], p1[1] - 5.08)
    assert check("05_pwr", s, d)

    s.gnd(p2[0], p2[1] + 5.08)
    assert check("06_gnd", s, d)

    s.junction(p2[0], p2[1])
    assert check("07_junction", s, d)

    s.label("VREF_DIV", p2[0] + 2.54, p2[1])
    assert check("08_label", s, d)

    s.no_connect(127, 38.1)
    assert check("09_noconnect", s, d)

    s.text("hello", 25.4, 20.32, size=2.0, bold=True)
    assert check("10_text", s, d)

    s.rect(88.9, 27.94, 116.84, 55.88, dash=True)
    assert check("11_rect", s, d)

    s.poly([(10, 10), (20, 10), (20, 20)])
    assert check("12_poly", s, d)

    print("\ndir:", d)


if __name__ == "__main__":
    main()
