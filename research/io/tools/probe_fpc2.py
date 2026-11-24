import pymupdf
doc = pymupdf.open(r"datasheets\rpi_cm4io-datasheet.pdf")
page = doc[10]
words = page.get_text("words")
for name,(ax,ay) in {"J15":(360,444),"J16":(360,531)}.items():
    print("=====", name)
    sel=[w for w in words if abs(w[0]-ax)<130 and abs(w[1]-ay)<90]
    sel.sort(key=lambda w:(round(w[1],0), w[0]))
    for w in sel:
        print(f"  {w[4]:<22} x={w[0]:6.1f} y={w[1]:6.1f}")
