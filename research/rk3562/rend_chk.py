import pymupdf
d=pymupdf.open("RK3562_datasheet_LCSC.pdf")
for pno in (18,19,20,21):
    d[pno].get_pixmap(dpi=170, clip=pymupdf.Rect(40,50,560,200)).save(f"chk_p{pno+1}.png")
print("ok")
