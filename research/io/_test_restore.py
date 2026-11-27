"""Restore the unit-10 block into sheet_08."""
p = 'generators/sheet_08_usb.py'
s = open(p, encoding='utf-8').read()
block = open('work/unit10_block.txt', encoding='utf-8').read()
anchor = '    # ============================================ PCIe AC coupling + sidebands'
i = s.index(anchor)
open(p, 'w', encoding='utf-8').write(s[:i] + block + s[i:])
print('restored %d chars' % len(block))