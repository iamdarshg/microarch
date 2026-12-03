"""Drop the outer-layer pours from the pre-route pour."""
from pathlib import Path

p = Path(__file__).with_name("pour_base.py")
s = p.read_text(encoding="utf-8")

OLD = """    for name in OUTERS:
        add_zone(board, board.GetLayerID(name), gnd, box, 0.30)
        print("  %-6s GND pour" % name)
"""
assert OLD in s, "outer pour loop anchor missing"
s = s.replace(OLD, "    # outer-layer pours deliberately omitted; see the OUTERS note\n")

OLD2 = 'print("outline %.2f x %.2f mm, pouring 4 zones"'
assert OLD2 in s, "count line anchor missing"
s = s.replace(OLD2, 'print("outline %.2f x %.2f mm, pouring the two inner planes"')

p.write_text(s, encoding="utf-8")
print("patched", p)