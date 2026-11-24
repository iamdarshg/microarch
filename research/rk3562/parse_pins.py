import pymupdf, json, re
d = pymupdf.open("RK3562_datasheet_LCSC.pdf")
rows=[]
for pno in range(17, len(d)):
    p=d[pno]
    words=[w for w in p.get_text("words") if 90 < w[1] < 800]
    # columns: name1 (x<260), no1 (260..295), name2 (295..505), no2 (>505)
    # build lines by y with tolerance
    lines=[]
    for w in sorted(words, key=lambda w:(w[1], w[0])):
        placed=False
        for L in lines:
            if abs(L["y"]-w[1])<3.0:
                L["w"].append(w); placed=True; break
        if not placed: lines.append({"y":w[1],"w":[w]})
    for L in lines:
        cols={0:[],1:[],2:[],3:[]}
        for w in sorted(L["w"], key=lambda w:w[0]):
            x=w[0]
            if x<258: c=0
            elif x<296: c=1
            elif x<505: c=2
            else: c=3
            cols[c].append(w[4])
        def j(c): return " ".join(cols[c]).strip()
        n1,n2,nm1,nm2 = j(0),j(1),j(2),j(3)
        if n1 and n2: rows.append((n1,n2))
        if nm1 and nm2: rows.append((nm1,nm2))
print("rows parsed:", len(rows))
# separate: pinname/ball pairs
pairs=[(a,b) for a,b in rows if re.match(r"^[A-Z0-9_/\.]+$", a) and re.match(r"^[0-9]?[A-Z]{1,2}[0-9]{1,2}$", b)]
print("pairs:", len(pairs))
json.dump(pairs, open("pin_pairs.json","w"), indent=0)
from collections import Counter
print("sample:", pairs[:12])
balls=[b for _,b in pairs]
print("unique balls:", len(set(balls)))
print("ball prefixes:", Counter([re.sub(r"[0-9]+$","",b) for b in balls]).most_common(12))
