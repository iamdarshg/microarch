import re, json, sys, os
d = sys.argv[1]
for code in ["C2939628","C80200","C34771"]:
    p = os.path.join(d,"raw",f"lcsc_{code}.html")
    h = open(p,encoding="utf-8",errors="ignore").read()
    print("="*70); print(code, "len", len(h))
    # manufacturer part number
    for pat in [r'<title>(.*?)</title>', r'"productModel"\s*:\s*"([^"]+)"', r'"productCode"\s*:\s*"([^"]+)"']:
        m = re.search(pat,h,re.S)
        if m: print("  ",pat[:22],"->",m.group(1)[:200].strip())
    # datasheet pdf url
    for m in re.finditer(r'https?://[^"\\\s<>]+?\.pdf', h):
        print("   PDF:", m.group(0))
    for m in re.finditer(r'"pdfUrl"\s*:\s*"([^"]+)"', h):
        print("   pdfUrl:", m.group(1))
    # stock
    for m in re.finditer(r'"stockNumber"\s*:\s*"?([0-9]+)', h):
        print("   stock:", m.group(1)); break
    # price list
    m = re.search(r'"productPriceList"\s*:\s*(\[.*?\])', h, re.S)
    if m:
        try:
            pl = json.loads(m.group(1))
            print("   prices:", [(x.get("ladder"), x.get("usdPrice"), x.get("currencySymbol")) for x in pl][:8])
        except Exception as e:
            print("   price parse err", e, m.group(1)[:300])
