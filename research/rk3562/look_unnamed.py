import pymupdf
d=pymupdf.open("RK3562_datasheet_LCSC.pdf")
for (pno,y0) in ((17,636),(17,227),(18,65),(19,67),(20,81),(21,67)):
    p=d[pno]
    print(f"=== page {pno+1} y={y0}")
    print("   ", repr(" ".join(p.get_text("text", clip=pymupdf.Rect(295,y0-8,509,y0+8)).split())))
    print("   ", repr(" ".join(p.get_text("text", clip=pymupdf.Rect(53,y0-8,260,y0+8)).split())))
