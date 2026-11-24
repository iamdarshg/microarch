import fitz, sys, json
doc = fitz.open(r"datasheets\rpi_cm4io-datasheet.pdf")
for pno in (10, 11):
    page = doc[pno]
    words = page.get_text("words")  # x0,y0,x1,y1,word,block,line,wordno
    print("===== PAGEINDEX", pno, "count", len(words))
    # find text near connectors J15/J16
    for w in words:
        if w[4] in ("J15","J16","J4","J5"):
            print("ANCHOR", w[4], round(w[0]), round(w[1]))
