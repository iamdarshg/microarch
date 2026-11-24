import sys, pymupdf, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
p = pathlib.Path(sys.argv[1])
doc = pymupdf.open(p)
for i in range(doc.page_count):
    t = doc[i].get_text()
    print(f"\n=============== PAGE {i+1} ===============")
    print(t.strip()[:3500])
