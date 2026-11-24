import re, json, os
codes = ["C473397","C473374","C415715","C3277029","C3019113","C213159","C2682616"]
for code in codes:
    p = os.path.join("raw", f"lcsc_{code}.html")
    if not os.path.exists(p):
        print(code, "MISSING"); continue
    h = open(p, encoding="utf-8", errors="ignore").read()
    m = re.search(r'<title>(.*?)</title>', h, re.S)
    title = m.group(1).strip()[:110] if m else "?"
    def g(pat):
        mm = re.search(pat, h)
        return mm.group(1) if mm else None
    model = g(r'"productModel"\s*:\s*"([^"]+)"')
    brand = g(r'"brandName"\s*:\s*"([^"]+)"')
    intro = g(r'"productIntroEn"\s*:\s*"([^"]{0,120})"')
    stock = g(r'"stockNumber"\s*:\s*"?([0-9]+)')
    prices = None
    mm = re.search(r'"productPriceList"\s*:\s*(\[.*?\])', h, re.S)
    if mm:
        try:
            pl = json.loads(mm.group(1))
            prices = [(x.get("ladder"), x.get("usdPrice")) for x in pl][:7]
        except Exception:
            prices = "ERR"
    print("="*80)
    print(f"{code}  title={title}")
    print(f"   model={model}  brand={brand}  stock={stock}")
    print(f"   intro={intro}")
    print(f"   prices={prices}")
    # package
    pkg = g(r'"encapStandard"\s*:\s*"([^"]+)"')
    print(f"   package={pkg}")
    pdfs = [u for u in set(re.findall(r'https?://[^"\\\s<>]+?\.pdf', h)) if 'lcsc.com/datasheet' in u]
    for u in sorted(pdfs)[:3]: print("   PDF:", u)
