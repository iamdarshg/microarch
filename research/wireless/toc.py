import sys, pymupdf, pathlib, json
p = pathlib.Path(sys.argv[1])
doc = pymupdf.open(p)
print(f"FILE {p.name} pages={doc.page_count}")
print(f"meta={json.dumps({k:v for k,v in doc.metadata.items() if v})[:400]}")
toc = doc.get_toc()
print(f"TOC entries={len(toc)}")
for lvl, title, pg in toc[:80]:
    print(f"  {'  '*(lvl-1)}{title}  [p{pg}]")
