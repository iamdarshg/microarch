import pymupdf
d=pymupdf.open("RK3562_datasheet_LCSC.pdf")
for i in (15,16):
    d[i].get_pixmap(dpi=200).save(f"pkg_p{i+1}.png")
print("ok")
