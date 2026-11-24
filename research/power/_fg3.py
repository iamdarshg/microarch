import re, json, os
codes = ["C881838","C2682616","C7497002"]
for code in codes:
    p = os.path.join("raw", f"lcsc_{code}.html")
    h = open(p, encoding="utf-8", errors="ignore").read()
    m = re.search(r'<title>(.*?)</title>', h, re.S)
    def g(pat):
        mm = re.search(pat, h)
        return mm.group(1) if mm else None
    print("="*80)
    print(f"{code}  {m.group(1).strip()[:110] if m else '?'}")
    print(f"   model={g(r'\"productModel\"\s*:\s*\"([^\"]+)\"')}  stock={g(r'\"stockNumber\"\s*:\s*\"?([0-9]+)')}")
    print(f"   package={g(r'\"encapStandard\"\s*:\s*\"([^\"]+)\"')}")
    print(f"   intro={g(r'\"productIntroEn\"\s*:\s*\"([^\"]{0,120})\"')}")
    mm = re.search(r'"productPriceList"\s*:\s*(\[.*?\])', h, re.S)
    if mm:
        try:
            pl = json.loads(mm.group(1))
            print("   prices=", [(x.get("ladder"), x.get("usdPrice")) for x in pl][:7])
        except Exception as e: print("   priceERR", e)
