"""Count the HT-HC01 V2 footprint pads from the datasheet drawing.

The mechanical page gives 1.50 mm pitch, 1.00 x 1.50 mm pads, a 13.50 mm
horizontal pad-row span and a 10.50 mm vertical span. Those numbers are
inconsistent with 38 pads if read naively (13.50/1.5 = 9 gaps = 10 pads per
long side, 10.50/1.5 = 7 gaps = 8 per short side, total 36). So the pad count
is established by counting squares in the rendered footprint view rather than
by assuming a symmetric ring.
"""
import os

import pymupdf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "research", "halow", "datasheets",
                   "Heltec_HT-HC01_V2_MM6108_Module_Datasheet.pdf")

doc = pymupdf.open(SRC)
page = doc[18]
r = page.rect
# footprint drawing occupies the lower half of the page
clip = pymupdf.Rect(r.x0 + 0.15 * r.width, r.y0 + 0.60 * r.height,
                    r.x0 + 0.85 * r.width, r.y0 + 0.95 * r.height)
pix = page.get_pixmap(matrix=pymupdf.Matrix(8, 8), clip=clip)
out = os.path.join(ROOT, "research", "halow", "hc01_v2_footprint_zoom.png")
pix.save(out)
print("wrote", out, pix.width, "x", pix.height)
