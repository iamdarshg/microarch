import pymupdf
d=pymupdf.open("RK3562_datasheet_LCSC.pdf")
p=d[17]
pix=p.get_pixmap(dpi=190, clip=pymupdf.Rect(40,90,560,420))
pix.save("page18_top.png")
print(pix.width, pix.height)
