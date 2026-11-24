import pymupdf, os
for name,out in (("C165948_KoreanHropartsElec_TYPE-C-31-M-12","tc16"),("C129018_KoreanHropartsElec_TYPE-C-31-M-04","tc24")):
    doc = pymupdf.open(f"datasheets/{name}.pdf")
    print(name, "pages", doc.page_count, [ (round(p.rect.width),round(p.rect.height)) for p in doc])
    pix = doc[0].get_pixmap(dpi=190)
    p = f"tools/{out}_p1.png"; pix.save(p)
    print("  saved", p, os.path.getsize(p))
