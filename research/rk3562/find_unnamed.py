import pymupdf, re
d=pymupdf.open("RK3562_datasheet_LCSC.pdf")
targets={"B20","B21","E2","E25","R3","R26","AF13","AF14","AF15","1D4","1D6","1D7","1H5","1H6","1L8","1L9","1R2","1R15"}
for pno in range(17,len(d)):
    p=d[pno]
    for t in targets:
        hits=p.search_for(t)
        if hits:
            print(t, "page", pno+1, [ (round(h.x0,1),round(h.y0,1)) for h in hits[:2] ])
