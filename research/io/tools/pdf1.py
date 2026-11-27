import sys, pymupdf
f = r"D:\CodeProjects\small-board\research\io\datasheets\C499918_Samsung_KLM8G1GETF-B041_eMMC.pdf"
d = pymupdf.open(f)
print("PAGES:", d.page_count)
print("META:", d.metadata.get("title"), "|", d.metadata.get("author"))
for i in range(min(4, d.page_count)):
    t = d[i].get_text()
    print(f"----- PAGE {i+1} -----")
    print(t[:1800])
