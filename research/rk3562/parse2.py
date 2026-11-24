import pymupdf
d = pymupdf.open("RK3562_datasheet_LCSC.pdf")
p = d[17]
words = p.get_text("words")
for w in words[:40]:
    print([round(x,1) for x in w[:4]], repr(w[4]))
