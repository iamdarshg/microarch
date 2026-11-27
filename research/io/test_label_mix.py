"""Does a LOCAL label merge with a GLOBAL label of the same name, cross-sheet?

`test_local_across_sheets.py` proved local<->local does not merge and
global<->global does. The project uses BOTH conventions for real signals
(`PMIC_SCL` is global on sheet 01 and local on sheet 03), so the mixed case
decides whether sheet 12 can put `RECOVERY_N` on a global label while sheet 01
keeps its local one.

One root, two children, same net name, one side `label`, other side
`global_label`. If the netlist shows two one-node nets, the mixed pair does NOT
connect and any cross-sheet signal drawn that way is an open circuit.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, r"D:\CodeProjects\small-board\generators")
import kicad_sch as K

KICAD_CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
PROJECT = "mixtest"


def parse_nets(t):
    nets, cur = {}, None
    for line in t.splitlines():
        m = re.search(r'\(net \(code "[^"]*"\) \(name "([^"]*)"\)', line)
        if m:
            cur = m.group(1)
            nets[cur] = []
            continue
        m = re.search(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', line)
        if m and cur:
            nets[cur].append((m.group(1), m.group(2)))
    return nets


def write(path, sch):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(sch.render())


def build(d):
    root_uuid = K.uid(PROJECT + "|root")
    root = K.Sch(PROJECT, sheet_path=f"{PROJECT}.kicad_sch",
                 title_block={"title": "mixed label test"}, paper="A3",
                 root_uuid=root_uuid)
    root.sheet("A", "a.kicad_sch", 25.4, 25.4, 60, 40, [], "2")
    root.sheet("B", "b.kicad_sch", 25.4, 90.0, 60, 40, [], "3")
    write(os.path.join(d, f"{PROJECT}.kicad_sch"), root)

    for fn, ref, kind in (("a.kicad_sch", "R1", "local"),
                          ("b.kicad_sch", "R2", "global")):
        sh = K.Sch(PROJECT, sheet_path=f"/{fn}",
                   title_block={"title": fn}, paper="A3",
                   root_uuid=root_uuid)
        x, y = 60.0, 60.0
        sh.comp("Device:R_Small", ref, "1k", x, y, rot=0)
        px, py = sh.pin("Device:R_Small", x, y, 0, None, "1")
        ex, ey = K.snap(px), K.snap(py - 2.54)
        sh.wire(px, py, ex, ey)
        if kind == "global":
            sh.global_label("SHARED", ex, ey, rot=90, shape="input",
                            justify="left")
        else:
            sh.label("SHARED", ex, ey, rot=90, justify="left")
        write(os.path.join(d, fn), sh)

    with open(os.path.join(d, "sym-lib-table"), "w", encoding="utf-8") as fh:
        fh.write("(sym_lib_table\n"
                 '  (version 7)\n'
                 f'  (lib (name "{PROJECT}")(type "KiCad")'
                 f'(uri "${{KIPRJMOD}}/{PROJECT}.kicad_sym"))\n'
                 ")\n")
    with open(os.path.join(d, f"{PROJECT}.kicad_sym"), "w",
              encoding="utf-8") as fh:
        fh.write('(kicad_symbol_lib (version 20231120) (generator "test"))\n')
    return os.path.join(d, f"{PROJECT}.kicad_sch")


def main():
    d = tempfile.mkdtemp(prefix="mixlbl_")
    try:
        root = build(d)
        net = os.path.join(d, "out.net")
        r = subprocess.run([KICAD_CLI, "sch", "export", "netlist",
                            "-o", net, root], capture_output=True, text=True)
        if r.returncode != 0:
            print("netlist FAILED rc=%d %s" % (r.returncode,
                                               (r.stderr or "")[:400]))
            return 2
        nets = parse_nets(open(net, encoding="utf-8", errors="replace").read())
        hits = {n: v for n, v in nets.items() if "SHARED" in n}
        print("nets named SHARED:", len(hits))
        for n, v in hits.items():
            print("   %r -> %s" % (n, v))
        merged = any(len(v) == 2 for v in hits.values())
        print("MIXED local<->global MERGES:", merged)
        return 0 if merged else 1
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())