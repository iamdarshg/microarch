"""Temporarily strip the unit-10 block from sheet_08 to test the annotation error."""
import sys

p = 'generators/sheet_08_usb.py'
s = open(p, encoding='utf-8').read()
start = s.index('    # ====================================================== SoC unit 10 =====')
end = s.index('    # ============================================ PCIe AC coupling + sidebands')
open('work/unit10_block.txt', 'w', encoding='utf-8').write(s[start:end])
open(p, 'w', encoding='utf-8').write(s[:start] + s[end:])
print('removed %d chars' % (end - start))