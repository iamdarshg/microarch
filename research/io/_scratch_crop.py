"""Crop a region of a PDF render to inspect detail. Renders via pymupdf if present."""
import sys

src, out = sys.argv[1], sys.argv[2]
x0, y0, x1, y1 = [int(v) for v in sys.argv[3:7]]

doc = None
try:
    import fitz
    doc = fitz.open(src)
except Exception as exc:  # noqa: BLE001
    print("no pymupdf:", exc)
    raise SystemExit(1)

page = doc[0]
mat = fitz.Matrix(3.0, 3.0)
pix = page.get_pixmap(matrix=mat, clip=fitz.Rect(x0, y0, x1, y1))
pix.save(out)
print("wrote %s (%dx%d)" % (out, pix.width, pix.height))