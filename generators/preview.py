"""Render a plotted schematic PDF to PNG for visual review.

Revised after the first attempt put a Windows path inside a `python -c`
string and died on a unicode-escape: paths go through argv, never inline.

    python -X utf8 generators/preview.py <pdf> <out.png> [dpi] [page]
"""
import os
import sys

import fitz

def main(argv):
    pdf = argv[1]
    out = argv[2]
    dpi = int(argv[3]) if len(argv) > 3 else 110
    page = int(argv[4]) if len(argv) > 4 else 0
    doc = fitz.open(pdf)
    pg = doc[page]
    pix = pg.get_pixmap(dpi=dpi)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    pix.save(out)
    mm = pg.rect
    print("page %.1f x %.1f pt = %.0f x %.0f mm -> %s (%d x %d px @ %d dpi)"
          % (mm.width, mm.height, mm.width * 25.4 / 72, mm.height * 25.4 / 72,
             out, pix.width, pix.height, dpi))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
