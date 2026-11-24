import pymupdf, re, json
d = pymupdf.open("RK3562_datasheet_LCSC.pdf")
text = "\n".join(d[i].get_text() for i in range(len(d)))
open("ds_full.txt","w",encoding="utf-8").write(text)
# find pin table pages
for i in range(len(d)):
    t = d[i].get_text()
    if "Pin Number List Information" in t:
        print("table starts page", i+1)
        break
