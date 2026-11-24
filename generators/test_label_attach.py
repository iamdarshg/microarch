"""Which label encoding makes a label attach to a wire end?

Sheet 01 currently reports `label_dangling` for every label placed with
rot=180/justify=right (the ones emitted for left-facing stubs) while the
right-facing rot=0 labels are fine. This isolates the encoding.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
import libs  # noqa: F401  (registers kicad/parts/*.kicad_sym into K.LOCAL_LIBS)
import kicad_sch as K

CASES = [
    ("rot0", 0, "left"),
    ("rot180", 180, "right"),
    ("rot180_left", 180, "left"),
    ("rot0_right", 0, "right"),
]

d = os.path.join(tempfile.gettempdir(), "labtest")
os.makedirs(d, exist_ok=True)

for name, rot, just in CASES:
    s = K.Sch("labtest", "", title=name, title_block={"rev": "A"},
              paper="A3", root_uuid=K.uid("labtest|" + name))
    cx, cy = s.comp("Device:R_Small", "R1", "10k", 100.0, 100.0, rot=0)
    # place a label at each pin's stub end, both orientations on one sheet
    for num, (dy, r) in (("1", (-5.08, rot)), ("2", (5.08, rot))):
        px, py = s.pin("Device:R_Small", cx, cy, 0, None, num)
        ex, ey = px, py + dy
        s.wire(px, py, ex, ey)
        s.label(f"NET_{name}_{num}", ex, ey, rot=r, justify=just)
    p = os.path.join(d, f"{name}.kicad_sch")
    open(p, "w", encoding="utf-8", newline="\n").write(s.render())

print("wrote", d)
