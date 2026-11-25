"""Does a LOCAL label with the SAME name merge across two child sheets?

`test_hier.py` proved that DIFFERENTLY-named local labels stay private, which is
expected. It did not answer the question that matters here: the generator labels
most SoC signals with `S.label()` (a LOCAL label), so if two sheets both say
`label "PMIC_SCL"` while sitting under one root sheet, do they join?

If they do not, every cross-sheet signal in the design is silently split into
one net per sheet, and the netlist exported from any SINGLE sheet looks correct
because that sheet was loaded as its own root. That is exactly the failure mode
worth a dedicated test: it is invisible until the whole project is assembled.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

KICAD_CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
PROJECT = "localtest"


def export_netlist(root_sch, d):
    net = os.path.join(d, "out.net")
    r = subprocess.run([KICAD_CLI, "sch", "export", "netlist", "-o", net,
                        root_sch], capture_output=True, text=True)
    if r.returncode != 0:
        print("   netlist FAILED rc=%d %s" % (r.returncode,
                                             (r.stderr or "")[:400]))
        return None
    with open(net, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def parse_nets(t):
    nets = {}
    cur = None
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


def build(d, label_kind, tag):
    """Two children under one root; both attach `label_kind` 'SHARED' to R pin 1."""
    root_uuid = K.uid(PROJECT + "|root")
    root = K.Sch(PROJECT, sheet_path=f"{PROJECT}.kicad_sch",
                 title_block={"title": tag}, paper="A3", root_uuid=root_uuid)
    root.sheet("A", "a.kicad_sch", 25.4, 25.4, 60, 40, [], "2")
    root.sheet("B", "b.kicad_sch", 25.4, 90.0, 60, 40, [], "3")
    write(os.path.join(d, f"{PROJECT}.kicad_sch"), root)

    for fn, ref in (("a.kicad_sch", "R1"), ("b.kicad_sch", "R2")):
        sh = K.Sch(PROJECT, sheet_path=f"/{fn}",
                   title_block={"title": fn}, paper="A3", root_uuid=root_uuid)
        x, y = 60.0, 60.0
        sh.comp("Device:R_Small", ref, "1k", x, y, rot=0)
        # pin 1 is the TOP pin in symbol space (-0, +2.54) -> up on screen
        px, py = sh.pin("Device:R_Small", x, y, 0, None, "1")
        ex, ey = K.snap(px), K.snap(py - 2.54)
        sh.wire(px, py, ex, ey)
        if label_kind == "global":
            sh.global_label("SHARED", ex, ey, rot=90, shape="input",
                            justify="left")
        else:
            sh.label("SHARED", ex, ey, rot=90, justify="left")
        write(os.path.join(d, fn), sh)

    tbl = os.path.join(d, "sym-lib-table")
    with open(tbl, "w", encoding="utf-8") as fh:
        fh.write("(sym_lib_table\n"
                 '  (version 7)\n'
                 f'  (lib (name "{PROJECT}")(type "KiCad")'
                 f'(uri "${{KIPRJMOD}}/{PROJECT}.kicad_sym"))\n'
                 ")\n")
    # EMPTY project library: the parts used here are from Device, which resolves
    # through the global table, so nothing needs to be in this file.
    with open(os.path.join(d, f"{PROJECT}.kicad_sym"), "w",
              encoding="utf-8") as fh:
        fh.write('(kicad_symbol_lib (version 20231120) (generator "test"))\n')
    return os.path.join(d, f"{PROJECT}.kicad_sch")


def write(path, sch):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(sch.render())


def case(kind):
    d = tempfile.mkdtemp(prefix=f"lbl_{kind}_")
    root = build(d, kind, f"local label cross-sheet test ({kind})")
    t = export_netlist(root, d)
    if t is None:
        return None
    nets = parse_nets(t)
    hit = {n: v for n, v in nets.items() if "SHARED" in n}
    print(f"  {kind:7s} nets named SHARED: {len(hit)}")
    for n, v in hit.items():
        print(f"          {n!r} -> {v}")
    keys = [v for v in hit.values()]
    merged = any(len(v) == 2 for v in keys)
    print(f"  {kind:7s} MERGED ACROSS SHEETS: {merged}")
    shutil.rmtree(d, ignore_errors=True)
    return merged


def main():
    K.LOCAL_LIBS.clear()
    print("two child sheets, one root, same label name in both:")
    g = case("global")
    l = case("local")
    print()
    print("VERDICT")
    print("  global label merges :", g)
    print("  local  label merges :", l)
    if l is False:
        print("  => every cross-sheet signal drawn with S.label() is SPLIT into")
        print("     one net per sheet when the project is assembled. Only")
        print("     global_label() carries a net between sheets.")
    return 0 if g else 1


if __name__ == "__main__":
    sys.exit(main())
