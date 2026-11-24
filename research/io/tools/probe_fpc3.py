import pymupdf
doc = pymupdf.open(r"datasheets\rpi_cm4io-datasheet.pdf")
page = doc[10]
words = page.get_text("words")
def near(xr, yr, tol=6):
    out=[]
    for w in words:
        if abs(w[0]-xr)<tol and abs(w[1]-yr)<tol:
            out.append(w[4])
    return out
for name, nx, lx in (("J15(DSI0)",384.7,361.9), ("J16(DSI1)",322.6,299.8)):
    print("=====", name)
    # collect pin numbers in this column
    pins=[]
    for w in words:
        if abs(w[0]-nx)<4 and w[4].isdigit():
            pins.append((w[1], int(w[4])))
    pins.sort()
    for y,p in pins:
        # nearest net label in label column
        cand=[w for w in words if abs(w[0]-lx)<40 and abs(w[1]-y)<3.2]
        cand.sort(key=lambda w:w[0])
        print(f"  pin {p:>2}  net={' '.join(c[4] for c in cand)}")
