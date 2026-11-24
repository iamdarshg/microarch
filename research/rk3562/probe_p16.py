import pymupdf
from collections import Counter
d=pymupdf.open("RK3562_datasheet_LCSC.pdf")
p=d[15]
dr=p.get_drawings()
print("drawings:", len(dr))
sizes=Counter()
for x in dr:
    r=x["rect"]
    sizes[(round(r.width,1), round(r.height,1))]+=1
print("top sizes:", sizes.most_common(12))
print("images:", len(p.get_images(full=True)))
for im in p.get_images(full=True)[:5]: print(im[:4])
print("xobjects:", p.get_xobjects()[:5] if hasattr(p,"get_xobjects") else "n/a")
