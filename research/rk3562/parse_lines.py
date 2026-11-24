import pymupdf, json, re
d = pymupdf.open("RK3562_datasheet_LCSC.pdf")
pairs=[]
for pno in range(17, len(d)):
    p=d[pno]
    xs=set(); ys=set()
    for dr in p.get_drawings():
        r=dr["rect"]
        if r.width<2 and r.height>3: xs.add(round(r.x0,1))
        if r.height<2 and r.width>3: ys.add(round(r.y0,1))
    xs=sorted(xs); ys=sorted([y for y in ys if y>90 and y<805])
    if len(xs)<4 or len(ys)<3: continue
    # column bands
    bands=[(xs[0],xs[1]),(xs[1],xs[2]),(xs[2],xs[3]),(xs[3],xs[4])] if len(xs)>=5 else [(53.9,259.2),(259.2,295.5),(295.5,507.3),(507.3,541.1)]
    for i in range(len(ys)-1):
        y0,y1=ys[i],ys[i+1]
        if y1-y0 < 8: continue
        txt=[]
        for (x0,x1) in bands:
            t=" ".join(p.get_text("text", clip=pymupdf.Rect(x0+0.6,y0+0.4,x1-0.6,y1-0.4)).split())
            txt.append(t)
        for a,b in ((txt[0],txt[1]),(txt[2],txt[3])):
            if a and b: pairs.append((a,b))
clean=[(a,b) for a,b in pairs if re.match(r"^[0-9]?[A-Z]{1,2}[0-9]{1,2}$",b) and a and len(a)<200]
print("pairs", len(clean), "unique balls", len(set(b for _,b in clean)))
json.dump(clean, open("pin_pairs.json","w"), indent=0)
# sanity: show a spread
for i in range(0,len(clean),40): print(clean[i][1], "|", clean[i][0][:70])
