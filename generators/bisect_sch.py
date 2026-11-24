"""Bisect why KiCad rejects the generated schematic.

Builds progressively larger files, adding exactly one element kind at a time, and
stops at the first rejection so the failing construct is unambiguous.
"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

KICAD_CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"


def try_file(tag, body, d):
    root = K.uid("bisect|root")
    head = ["(kicad_sch", "\t(version 20250114)", '\t(generator "eeschema")',
            '\t(generator_version "9.0")', f'\t(uuid "{root}")', '\t(paper "A3")']
    tail = ['\t(sheet_instances', '\t\t(path "/"', '\t\t\t(page "1")', "\t\t)",
            "\t)", "\t(embedded_fonts no)", ")"]
    path = os.path.join(d, tag + ".kicad_sch")
    open(path, "w", encoding="utf-8").write("\n".join(head + body + tail) + "\n")
    pdf = os.path.join(d, tag + ".pdf")
    r = subprocess.run([KICAD_CLI, "sch", "export", "pdf", "--output", pdf, path],
                       capture_output=True, text=True)
    ok = r.returncode == 0
    print(f"{'PASS' if ok else 'FAIL'}  {tag}")
    if not ok:
        err = (r.stderr or r.stdout).strip()
        print("     ", err[:800])
    return ok, r


def main():
    d = tempfile.mkdtemp(prefix="bisect-")
    s = K.Sch("bisect", "", root_uuid=K.uid("bisect|root"))

    # 1: empty but valid
    ok, _ = try_file("01_empty", [], d)

    # 2: one lib symbol only
    s.use("Device:R_Small", "R_Small")
    lib = ["\t(lib_symbols"]
    for k in sorted(s.libs):
        lib.append(K._indent(s.libs[k], 2))
    lib.append("\t)")
    ok2, _ = try_file("02_libsym", lib, d)

    # 3: lib symbol + one instance, no properties beyond the minimum
    inst = f'''\t(symbol
\t\t(lib_id "Device:R_Small")
\t\t(at 63.5 38.1 0)
\t\t(unit 1)
\t\t(exclude_from_sim no)
\t\t(in_bom yes)
\t\t(on_board yes)
\t\t(dnp no)
\t\t(uuid "{K.uid('i1')}")
\t\t(property "Reference" "R1"
\t\t\t(at 66.04 36.83 0)
\t\t\t(effects
\t\t\t\t(font
\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t)
\t\t\t\t(justify left)
\t\t\t)
\t\t)
\t\t(property "Value" "10k"
\t\t\t(at 66.04 39.37 0)
\t\t\t(effects
\t\t\t\t(font
\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t)
\t\t\t\t(justify left)
\t\t\t)
\t\t)
\t\t(property "Footprint" ""
\t\t\t(at 63.5 38.1 0)
\t\t\t(effects
\t\t\t\t(font
\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t)
\t\t\t\t(hide yes)
\t\t\t)
\t\t)
\t\t(property "Datasheet" "~"
\t\t\t(at 63.5 38.1 0)
\t\t\t(effects
\t\t\t\t(font
\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t)
\t\t\t\t(hide yes)
\t\t\t)
\t\t)
\t\t(pin "1"
\t\t\t(uuid "{K.uid('p1')}")
\t\t)
\t\t(pin "2"
\t\t\t(uuid "{K.uid('p2')}")
\t\t)
\t\t(instances
\t\t\t(project "bisect"
\t\t\t\t(path "/{K.uid('bisect|root')}"
\t\t\t\t\t(reference "R1")
\t\t\t\t\t(unit 1)
\t\t\t\t)
\t\t\t)
\t\t)
\t)'''
    ok3, _ = try_file("03_instance", lib + [inst], d)

    # 4: add the Description property (KiCad 9 wants it on instances)
    inst4 = inst.replace('\t\t(pin "1"', '''\t\t(property "Description" "Resistor"
\t\t\t(at 63.5 38.1 0)
\t\t\t(effects
\t\t\t\t(font
\t\t\t\t\t(size 1.27 1.27)
\t\t\t\t)
\t\t\t\t(hide yes)
\t\t\t)
\t\t)
\t\t(pin "1"''')
    ok4, _ = try_file("04_desc", lib + [inst4], d)

    print()
    print("dir:", d)


if __name__ == "__main__":
    main()
