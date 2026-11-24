import pymupdf
d=pymupdf.open("RK3562_datasheet_LCSC.pdf")
for i in range(10,18):
    t=d[i].get_text()
    if "FCCSP" in t or "Ball" in t or "Package" in t:
        print(i+1, "|", " ".join(t.split())[:200])
