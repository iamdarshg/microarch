"""Render the HT-HC01 V2 mechanical/footprint page so pad geometry can be read.

The vendor publishes the footprint only as an Altium .PcbLib (2.8 MB binary), so
the practical route is to read the dimensioned drawing on page 19 of the
datasheet. The page is raster art, hence a render rather than a text dump.
"""
import os
import sys

import pymupdf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "research", "halow", "datasheets",
                   "Heltec_HT-HC01_V2_MM6108_Module_Datasheet.pdf")
OUT = os.path.join(ROOT, "research", "halow")


def main():
    doc = pymupdf.open(SRC)
    page = doc[18]  # page 19: "5 Hardware Dimensions"
    pix = page.get_pixmap(matrix=pymupdf.Matrix(4, 4))
    p = os.path.join(OUT, "hc01_v2_dims_p19.png")
    pix.save(p)
    print("wrote", p, pix.width, "x", pix.height)
    print("--- text ---")
    print(page.get_text()[:1500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
