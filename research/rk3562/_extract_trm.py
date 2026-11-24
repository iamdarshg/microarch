import sys, json
from pypdf import PdfReader
base = r"D:\codeporjects\small-board\research\rk3562"
for name in ["RK3562_TRM_V1.0_Part1", "RK3562_TRM_V1.0_Part2", "RK3562_datasheet_V2.1_rockchip_fr"]:
    src = base + "\\" + name + ".pdf"
    out = base + "\\" + name + ".txt"
    r = PdfReader(src)
    n = len(r.pages)
    with open(out, "w", encoding="utf-8") as f:
        for i, pg in enumerate(r.pages):
            try:
                t = pg.extract_text() or ""
            except Exception as e:
                t = "[[EXTRACT_ERROR %s]]" % e
            f.write("\n=== PAGE %d ===\n" % (i+1))
            f.write(t)
            if (i+1) % 200 == 0:
                f.flush()
                print(name, i+1, "/", n, flush=True)
    print("DONE", name, n, flush=True)