import re

p = r'D:\CodeProjects\small-board\research\rk3562\raw\lcsc_C29779896.html'
h = open(p, encoding='utf-8', errors='ignore').read()
keys = ['MSL', 'moisture', 'minPacketNumber', 'productModel', 'encapStandard', 'stockNumber',
        'pdfUrl', 'productUnit', 'minPacketUnit', 'isReel', 'split', 'minBuyNumber',
        'brandNameEn', 'productGradePlateName', 'productIntro']

for k in keys:
    m = re.search(re.escape(k) + r'"?\s*[:=]\s*"?([^",}\]]{0,80})', h, re.I)
    if m:
        print(f'{k} = {m.group(1)[:80]!r}')

# price ladder
print('--- price ladder ---')
for m in re.finditer(r'\{"ladder":(\d+),"currencySymbol":"([^"]*)","currency":"([^"]*)","productPrice":([\d.]+),"usdPrice":([\d.]+),"extPrice":([\d.]+)\}', h):
    print(m.groups())