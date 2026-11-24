import sys, pymupdf, os
src, dst = sys.argv[1], sys.argv[2]
doc = pymupdf.open(src)
out = []
for i, page in enumerate(doc):
    out.append(f"\n===== PAGE {i+1} =====\n")
    out.append(page.get_text("text"))
with open(dst, "w", encoding="utf-8") as f:
    f.write("".join(out))
print(f"{os.path.basename(src)}: {len(doc)} pages -> {dst}")
