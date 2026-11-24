import pymupdf
d=pymupdf.open("RK3562_datasheet_LCSC.pdf")
p=d[19]
ws=[w for w in p.get_text("words") if 90<w[1]<150]
for w in sorted(ws,key=lambda w:(w[1],w[0])):
    print(f"{w[0]:6.1f} {w[1]:6.1f} {w[2]:6.1f} {w[3]:6.1f}  {w[4]!r}")
