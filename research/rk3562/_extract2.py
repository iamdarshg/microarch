import os, pypdf, traceback
srcs = [r"D:\CodeProjects\small-board\research\rk3562\FET3562-UP4-SoM-Product-Brief.pdf",
        r"D:\CodeProjects\small-board\research\rk3562\FET3562-C-SoM-OK3562-C-SBC-brief.pdf"]
for src in srcs:
    print("=====", os.path.basename(src))
    try:
        r = pypdf.PdfReader(src)
        print("PAGES:", len(r.pages))
        parts=[]
        for i,p in enumerate(r.pages):
            try: t = p.extract_text() or ""
            except Exception as e: t = "<<ERR %s>>" % e
            parts.append("=== PAGE %d ===\n" % (i+1) + t)
        txt = "\n".join(parts)
        open(src.replace(".pdf",".txt"),"w",encoding="utf-8").write(txt)
        print("CHARS", len(txt))
        print(txt[:4000])
    except Exception:
        traceback.print_exc()
