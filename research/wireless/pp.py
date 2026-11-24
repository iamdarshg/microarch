import sys, pymupdf, pathlib, io
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
p = pathlib.Path(sys.argv[1]); a=int(sys.argv[2]); b=int(sys.argv[3])
doc = pymupdf.open(p)
for i in range(a-1, min(b, doc.page_count)):
    print(f"\n=============== PAGE {i+1} ===============")
    print(doc[i].get_text())
