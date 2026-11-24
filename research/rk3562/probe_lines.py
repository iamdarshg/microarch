import pymupdf, json, re
d = pymupdf.open("RK3562_datasheet_LCSC.pdf")
p = d[17]
draw = p.get_drawings()
xs=set(); ys=set()
for dr in draw:
    r=dr["rect"]
    if r.width < 2: xs.add(round(r.x0,1))
    if r.height < 2: ys.add(round(r.y0,1))
print("vlines", sorted(xs)[:12], len(xs))
print("hlines", sorted(ys)[:12], len(ys))
print("page size", p.rect)
