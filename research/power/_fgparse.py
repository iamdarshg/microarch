import re, json, os
codes = ["C2682616","C54418","C136333"]
for code in codes:
    p = os.path.join("raw", f"lcsc_{code}.html")
    h = open(p, encoding="utf-8", errors="ignore").read()
    print("="*72); print(code, "len", len(h))
    m = re.search(r'<title>(.*?)</title>', h, re.S)
    if m: print("  title:", m.group(1).strip()[:160])
    for pat in [r'"productModel"\s*:\s*"([^"]+)"', r'"brandName"\s*:\s*"([^"]+)"',
                r'"productIntroEn"\s*:\s*"([^"]{0,200})"']:
        mm = re.search(pat, h)
        if mm: print("  ", pat.split('"')[1], "->", mm.group(1)[:200])
    for mm in re.finditer(r'"stockNumber"\s*:\s*"?([0-9]+)', h):
        print("   stock:", mm.group(1)); break
    mm = re.search(r'"productPriceList"\s*:\s*(\[.*?\])', h, re.S)
    if mm:
        try:
            pl = json.loads(mm.group(1))
            print("   prices:", [(x.get("ladder"), x.get("usdPrice")) for x in pl][:8])
        except Exception as e:
            print("   price parse err", e)
    pdfs = set(re.findall(r'https?://[^"\\\s<>]+?\.pdf', h))
    for u in sorted(pdfs)[:4]: print("   PDF:", u)
