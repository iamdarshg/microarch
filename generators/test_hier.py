"""Prove that multi-sheet connectivity works before building 14 sheets on it.

The design will be one root sheet holding sheet symbols (no hierarchical pins)
plus child sheets, with every cross-sheet net carried by a GLOBAL label. That
is a real, common KiCad pattern, but it has to be confirmed rather than assumed:
if global labels do not merge nets across sheets, every sheet would look correct
in isolation and the netlist would be a board full of single-pin nets.

The test puts one resistor in each of two child sheets, gives pin 1 of both the
same global label, and checks the netlist has ONE net containing both pins (and
that a second, unshared label does not merge with them).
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
PROJECT = "hier-test"


def netlist(sch, d):
    net = os.path.join(d, "out.net")
    r = subprocess.run([KICAD_CLI, "sch", "export", "netlist", "-o", net, sch],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print("   netlist FAILED rc=%d %s" % (r.returncode,
                                             (r.stderr or "")[:400]))
        return None
    return open(net, encoding="utf-8").read()


def parse_nets(t):
    """Consume the (nets ...) section line-wise: node lists are nested, so a
    single regex across them silently returns nothing."""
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


def main():
    root_uuid = K.uid(PROJECT + "|root")
    root = K.Sch(PROJECT, sheet_path=f"{PROJECT}.kicad_sch",
                 title_block={"title": "global label test"}, paper="A3",
                 root_uuid=root_uuid)

    children = {}
    for i, fn in enumerate(("child_a.kicad_sch", "child_b.kicad_sch")):
        sh = K.Sch(PROJECT, sheet_path=f"/{fn}",
                   title_block={"title": f"child {i}"}, paper="A3",
                   root_uuid=root_uuid)
        children[fn] = sh

    # sheet symbols, deliberately with NO hierarchical pins
    root.sheet("CHILD_A", "child_a.kicad_sch", 25.4, 25.4, 60, 40, [], "2")
    root.sheet("CHILD_B", "child_b.kicad_sch", 25.4, 90, 60, 40, [], "3")

    # build inside the children so they know their own sheet paths
    ca = K.Sch(PROJECT, sheet_path="/child_a.kicad_sch",
               title_block={"title": "child a"}, paper="A3", root_uuid=root_uuid)
    cb = K.Sch(PROJECT, sheet_path="/child_b.kicad_sch",
               title_block={"title": "child b"}, paper="A3", root_uuid=root_uuid)

    for sh, ref in ((ca, "R1"), (cb, "R2")):
        x, y = 63.5, 63.5
        sh.comp("Device:R_Small", ref, "10k", x, y, rot=0)
        p1 = sh.pin("Device:R_Small", x, y, 0, None, "1")
        p2 = sh.pin("Device:R_Small", x, y, 0, None, "2")
        sh.global_label("SHARED_NET", *p1, rot=0, shape="bidirectional")
        sh.global_label(f"LOCAL_{ref}", *p2, rot=0, shape="bidirectional")

    # the sheet *symbols* live in the root; the child files must be the ones
    # carrying the parts, so write the ca/cb objects, not children[]
    d = os.path.join(tempfile.gettempdir(), PROJECT)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    K.write_project(d, PROJECT, root_uuid, root,
                    {"child_a.kicad_sch": ca, "child_b.kicad_sch": cb})

    t = netlist(os.path.join(d, f"{PROJECT}.kicad_sch"), d)
    if t is None:
        return
    nets = parse_nets(t)

    print("nets found:")
    for name, nodes in nets.items():
        print(f"  {name:24s} {nodes}")

    shared = [n for n in nets if n.rstrip("/").endswith("SHARED_NET")]
    print(f"\nglobal-label nets containing SHARED_NET: {shared}")
    ok = False
    for n in shared:
        pins = set(nets[n])
        if ("R1", "1") in pins and ("R2", "1") in pins:
            ok = True
            print(f"  PASS: {n} joins R1.1 and R2.1 across sheets")
    print("\nGLOBAL LABEL ACROSS SHEETS:", "WORKS" if ok else "DOES NOT WORK")
    # sanity: the private labels must NOT be merged with each other
    priv = [n for n in nets if "LOCAL_R1" in n or "LOCAL_R2" in n]
    print("private nets:", priv)
    print("private nets stay separate:",
          not any(len(nets[n]) > 1 for n in priv))


if __name__ == "__main__":
    main()