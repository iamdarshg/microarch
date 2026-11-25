"""One-shot: separate the analog-tap row from the VCCIO row.

MEASURED DEFECT: after adding the VCCIO 0 R links at y=33.02 the netlist showed

    MIPI_CSI_1V8 = 16 nodes incl. R101.2 (DSI_AVDD_0V9), R102.2 (DSI_AVDD_1V8),
                   D101.1 (VCC_3V3), R105..R110.1 (VCC_3V3), U1.1M14 (USB_AVDD_3V3)

i.e. four unrelated power rails merged into one net. Cause: a vertical R_Small
with a stub and a label on each end occupies 5.08 mm of body plus 2.54 mm of stub
plus ~1.8 mm of text on BOTH sides = 13.8 mm of vertical space, but the two rows
sat at y=24.0 and y=33.02 -- 9.02 mm apart. The lower edge of the upper row's
pin-2 label (y = 24.0 - 5.08 = 18.92) and the upper edge of the lower row's
pin-1 label (y = 33.02 + 5.08 = 38.1) meant the label anchors of DIFFERENT nets
landed within a label's height of each other, and KiCad merges any two labels at
the same anchor point.

`assert_no_foreign` did not catch it because it compares WIRE segments, and this
was a label-on-label coincidence -- worth knowing: label anchor collisions need
the netlist check, not the geometry check.

Fix: rows at y=17.78 and y=33.02 = 15.24 mm apart, which clears 13.8 mm with
margin.
"""
import io

P = "generators/sheet_01_soc.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''        S.series_res(src, dst, "0R", ref("R"), 40.0 + i * 30.48, 24.0)'''
NEW = '''        S.series_res(src, dst, "0R", ref("R"), 40.0 + i * 30.48, 17.78)'''
assert s.count(OLD) == 1
s = s.replace(OLD, NEW)

OLD2 = '''    S.text("Analog PHY rails are filter'''
assert s.count(OLD2) == 1
s = s.replace(
    OLD2,
    '''    S.text("Rows are 15.24mm apart: a vertical R_Small with a label on each end "
           "needs 13.8mm,", 40.0, 44.0, size=1.016, italic=True)
    S.text("and two rows closer than that put different nets' label anchors "
           "inside one", 40.0, 47.0, size=1.016, italic=True)
    S.text("label height, which KiCad merges. Analog PHY rails are filter''')

io.open(P, "w", encoding="utf-8").write(s)
print("patched: analog taps moved to y=17.78")
