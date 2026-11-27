import re, json, collections

D = r'D:\CodeProjects\small-board\research\rk3562'
trm = open(D + r'\RK3562_TRM_V1.0_Part1.txt', encoding='utf-8', errors='replace').read()
dsp = open(D + r'\ds_pinlist_layout.txt', encoding='utf-8', errors='replace').read()

# 1) pull-control register reset values from TRM register summary table
regs = {}
for m in re.finditer(r'(GPIO([0-4])_IOC_GPIO\2([A-D])_P)\s+0x([0-9A-Fa-f]{4})\s+W\s+0x([0-9A-Fa-f]{8})', trm):
    regs[(m.group(2), m.group(3))] = int(m.group(5), 16)
print('pull registers found:', len(regs))
for k in sorted(regs):
    print('  GPIO%s%s_P = 0x%08X' % (k[0], k[1], regs[k]))

enc = {0: 'Z', 1: 'u', 2: 'd', 3: '?'}
# 2) GPIO pin -> suffix from datasheet pin list
pin_suffix = {}
for m in re.finditer(r'GPIO([0-4])_([A-D])(\d)_([udz])', dsp):
    pin_suffix[(m.group(1), m.group(2), int(m.group(3)))] = m.group(4)
print('\ndatasheet gpio pins with suffix:', len(pin_suffix))
print('suffix histogram:', collections.Counter(pin_suffix.values()))

# 3) cross-check
agree = collections.Counter()
mismatch = []
missing = 0
for (bank, grp, bit), suf in sorted(pin_suffix.items()):
    key = (bank, grp)
    if key not in regs:
        missing += 1
        continue
    val = (regs[key] >> (2 * bit)) & 0x3
    pred = enc[val]
    if pred == suf:
        agree['match'] += 1
    else:
        agree['mismatch'] += 1
        mismatch.append((bank, grp, bit, suf, pred, hex(regs[key])))
print('\nagree:', dict(agree), 'regs-missing:', missing)
print('\nmismatches (%d):' % len(mismatch))
for x in mismatch:
    print('  GPIO%s_%s%d datasheet=_%s  register predicts=_%s  (reg=%s)' % x)
