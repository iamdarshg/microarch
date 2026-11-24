import pymupdf, json, re
d = pymupdf.open("RK3562_datasheet_LCSC.pdf")
pairs=[]
for pno in range(17, len(d)):
    p=d[pno]
    tabs=p.find_tables()
    for t in tabs.tables:
        for row in t.rows:
            cells=row.cells
            boxes=[c for c in cells if c]
            if len(boxes)<4: continue
            # group into 2 halves by x
            left=[c for c in boxes if c[0]<270]; right=[c for c in boxes if c[0]>=270]
            def celltext(c):
                return " ".join(p.get_text("text", clip=pymupdf.Rect(c)).split())
            for half in (left,right):
                if len(half)<2: continue
                a=celltext(half[0]); b=celltext(half[-1])
                if a and b: pairs.append((a,b))
print("raw pairs", len(pairs))
clean=[]
for a,b in pairs:
    if re.match(r"^[0-9]?[A-Z]{1,2}[0-9]{1,2}$", b) and re.match(r"^[A-Za-z0-9_/\.]+$", a):
        clean.append((a,b))
print("clean", len(clean), "unique balls", len(set(b for _,b in clean)))
json.dump(clean, open("pin_pairs.json","w"), indent=0)
for a,b in clean[:10]: print(b, a)
