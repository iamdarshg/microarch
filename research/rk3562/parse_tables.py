import pymupdf, json, re
d = pymupdf.open("RK3562_datasheet_LCSC.pdf")
allrows=[]
for pno in range(17, len(d)):
    p=d[pno]
    try:
        tabs=p.find_tables()
    except Exception as e:
        print("no tables page",pno+1,e); continue
    for t in tabs.tables:
        rows=t.extract()
        if rows: allrows.append((pno+1, rows))
print("pages with tables:", [(p,len(r)) for p,r in allrows])
if allrows:
    print("first page rows sample:")
    for r in allrows[0][1][:6]: print(r)
