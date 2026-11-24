"""Isolate why KiCad reports label_dangling although the netlist names the net.

Facts so far, from the rot0 case: the label sits exactly on a wire endpoint, the
netlist *does* name the net after it (`/NET_rot0_1`), yet ERC still says
"Label not connected to anything". So the net name proves connectivity and the
ERC flag is the anomaly. This matrix varies one thing at a time against the
encoding real KiCad schematics use (`justify left bottom`, see
demos/royalblue54L_feather/sch/Connectors.kicad_sch).
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
import libs  # noqa: F401
import kicad_sch as K

D = os.path.join(tempfile.gettempdir(), "labtest2")
os.makedirs(D, exist_ok=True)

CASES = {
    # name: (justify, where)
    "a_leftbottom_end": ("left bottom", "end"),
    "b_left_end": ("left", "end"),
    "c_nojustify_end": (None, "end"),
    "d_leftbottom_pin": ("left bottom", "pin"),
    "e_leftbottom_wiremid": ("left bottom", "wiremid"),
    "f_bare_nojustify_rot90": (None, "rot90"),
}

for name, (just, where) in CASES.items():
    s = K.Sch("labtest2", "", title=name, title_block={"rev": "A"},
              paper="A3", root_uuid=K.uid("labtest2|" + name))
    cx, cy = s.comp("Device:R_Small", "R1", "10k", 100.0, 100.0, rot=0)
    px, py = s.pin("Device:R_Small", cx, cy, 0, None, "1")
    if where == "end":
        s.wire(px, py, px, py - 7.62)
        s.label(f"N_{name}", px, py - 7.62, rot=0,
                **({} if just is None else {"justify": just}))
    elif where == "pin":
        s.label(f"N_{name}", px, py, rot=0,
                **({} if just is None else {"justify": just}))
    elif where == "wiremid":
        # chain of two segments, label at the joint (a real wire endpoint)
        s.wire(px, py, px, py - 3.81)
        s.wire(px, py - 3.81, px, py - 7.62)
        s.label(f"N_{name}", px, py - 3.81, rot=0,
                **({} if just is None else {"justify": just}))
    else:  # rot90
        s.wire(px, py, px - 7.62, py)
        s.label(f"N_{name}", px, py, rot=90,
                **({} if just is None else {"justify": just}))
    open(os.path.join(D, name + ".kicad_sch"), "w",
         encoding="utf-8", newline="\n").write(s.render())

print("wrote", D)
print(" ".join(CASES))
