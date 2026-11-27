import sys, pypdf, os
src = r"D:\CodeProjects\small-board\research\rk3562\RK3562_datasheet_LCSC.pdf"
r = pypdf.PdfReader(src)
print("PAGES:", len(r.pages))
out = []
for i, p in enumerate(r.pages):
    try:
        t = p.extract_text() or ""
    except Exception as e:
        t = "<<ERR %s>>" % e
    out.append("\n===== PAGE %d =====\n" % (i+1) + t)
txt = "\n".join(out)
with open(r"D:\CodeProjects\small-board\research\rk3562\RK3562_datasheet_LCSC.txt", "w", encoding="utf-8") as f:
    f.write(txt)
print("CHARS:", len(txt))
print(txt[:3000])
