import re, json, os
# candidate known LCSC codes for BQ27441 variants & CW2015 & MAX17048 family
codes = ["C54418","C2682616","C136333","C107035","C18799","C48161","C95111","C27491"]
for code in codes:
    p = os.path.join("raw", f"lcsc_{code}.html")
    if not os.path.exists(p):
        print(code, "MISSING"); continue
    h = open(p, encoding="utf-8", errors="ignore").read()
    m = re.search(r'<title>(.*?)</title>', h, re.S)
    t = m.group(1).strip()[:90] if m else "?"
    print(f"{code:12} {t}")
