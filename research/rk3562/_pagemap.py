import re, sys

def pagemap(path):
    txt = open(path, encoding='utf-8', errors='ignore').read()
    pages = re.split(r'\n=== PAGE (\d+) ===\n', txt)
    # pages[0] is preamble; then pairs (num, body)
    out = []
    if len(pages) > 1:
        for i in range(1, len(pages), 2):
            out.append((int(pages[i]), pages[i+1]))
    return out

def find(path, patterns, label):
    pm = pagemap(path)
    print('###', label)
    for pat in patterns:
        hits = []
        for num, body in pm:
            if re.search(pat, body):
                hits.append(num)
        print(f'  {pat!r} -> pages {hits[:12]}')

ds = r'D:\codeporjects\small-board\research\rk3562\RK3562_datasheet_V2.1.txt'
trm1 = r'D:\codeporjects\small-board\research\rk3562\RK3562_TRM_V1.0_Part1.txt'

find(ds, [
    r'FCCSP478L',
    r'Moisture sensitivity',
    r'DDR3-2133',
    r'Support 32bits data width',
    r'VCCIO1,VCCIO2',
    r'Recommended operating condition',
    r'Support 1600Mpix',
    r'GPIO x108',
], 'DATASHEET V2.1')

find(trm1, [
    r'Support up to 4 ranks',  # wording may differ
    r'Dynamic Memory Interface',
    r'Voltage Domain and Power Domain Summary',
    r'External power on reset',
    r'system code download by USB OTG',
    r'Support 32-bit, 16-bit, 8-bit',
], 'TRM PART1')
