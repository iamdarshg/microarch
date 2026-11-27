"""Same-sheet local+global of the same name: do they merge, and do they bridge
to a THIRD sheet that only has the local label?

The project relies on this by accident or design: sheet 01 draws `UART0_TX_M0`
as a LOCAL label on the SoC pin stub (soc_pins labels by pin name) AND as a
GLOBAL label in its "Debug UART0" section, and the assembled netlist shows the
SoC pin and TP101 on one net. Sheet 12 needs the same trick for `RECOVERY_N`:
sheet 01 has it local only, and sheet 12 must reach it without touching 01.

Case: sheet A = local only; sheet B = local + global; sheet C = global only.
If the netlist has one three-node net, B's global label bridges A's local net
to C.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, r"D:\CodeProjects\small-board\generators")
import kicad_sch as K

KICAD_CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
PROJECT = "bridgetest"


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


def one_sheet(d, root_uuid, fn, spec):
    """spec = list of (ref, [label kinds]) on the pin-1 stub."""
    sh = K.Sch(PROJECT, sheet_path=f"/{fn}", title_block={"title": fn},
               paper="A3", root_uuid=root_uuid)
    x = 60.0
    for i, (ref, kinds) in enumerate(spec):
        y = 60.0 + i * 30.0
        sh.comp("Device:R_Small", ref, "1k", x, y, rot=0)
        px, py = sh.pin("Device:R_Small", x, y, 0, None, "1")
        ex, ey = K.snap(px), K.snap(py - 2.54)
        sh.wire(px, py, ex, ey)
        for kind in kinds:
            if kind == "global":
                sh.global_label("SHARED", ex, ey, rot=90, shape="input",
                                justify="left")
            else:
                sh.label("SHARED", ex, ey, rot=90, justify="left")
    write(os.path.join(d, fn), sh)


def main():
    d = tempfile.mkdtemp(prefix="bridge_")
    try:
        root_uuid = K.uid(PROJECT + "|root")
        root = K.Sch(PROJECT, sheet_path=f"{PROJECT}.kicad_sch",
                     title_block={"title": "bridge test"}, paper="A3",
                     root_uuid=root_uuid)
        root.sheet("A", "a.kicad_sch", 25.4, 25.4, 60, 40, [], "2")
        root.sheet("B", "b.kicad_sch", 25.4, 90.0, 60, 40, [], "3")
        root.sheet("C", "c.kicad_sch", 25.4, 140.0, 60, 40, [], "4")
        write(os.path.join(d, f"{PROJECT}.kicad_sch"), root)
        one_sheet(d, root_uuid, "a.kicad_sch", [("R1", ["local"])])
        one_sheet(d, root_uuid, "b.kicad_sch",
                  [("R2", ["local", "global"]), ("R3", ["local"])])
        one_sheet(d, root_uuid, "c.kicad_sch", [("R4", ["global"])])
        with open(os.path.join(d, "sym-lib-table"), "w",
                  encoding="utf-8") as fh:
            fh.write("(sym_lib_table\n"
                     '  (version 7)\n'
                     f'  (lib (name "{PROJECT}")(type "KiCad")'
                     f'(uri "${{KIPRJMOD}}/{PROJECT}.kicad_sym"))\n)\n')
        with open(os.path.join(d, f"{PROJECT}.kicad_sym"), "w",
                  encoding="utf-8") as fh:
            fh.write('(kicad_symbol_lib (version 20231120) '
                     '(generator "test"))\n')
        net = os.path.join(d, "out.net")
        r = subprocess.run([KICAD_CLI, "sch", "export", "netlist",
                            "-o", net, os.path.join(d, f"{PROJECT}.kicad_sch")],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print("FAILED rc=%d %s" % (r.returncode, (r.stderr or "")[:400]))
            return 2
        nets = parse_nets(open(net, encoding="utf-8",
                               errors="replace").read())
        hits = {n: v for n, v in nets.items() if "SHARED" in n}
        print("nets named SHARED:", len(hits))
        for n, v in sorted(hits.items()):
            print("   %-28r -> %s" % (n, v))
        all_nodes = sorted(tuple(sorted(v)) for v in hits.values())
        bridged = any(len(v) == 4 for v in hits.values())
        print("all four pins on one net (A-local + B-local/global + C-global):",
              bridged)
        print("R2's local and global label same sheet merged:",
              any(set(v) >= {("R2", "1"), ("R3", "1")}
                  for v in hits.values() if len(v) >= 3))
        print("groups:", all_nodes)
        return 0 if bridged else 1
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())