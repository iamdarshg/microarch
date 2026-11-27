import re, glob, os, sys
ROOT = r'D:\CodeProjects\small-board'
sys.path.insert(0, os.path.join(ROOT, 'generators'))
import libs, kicad_sch as K

print('== top symbol names ==')
for lib in ('tusb320', 'tps2561', 'afc01_s40', 'esd4e05'):
    print(lib, '->', list(K.lib_blocks(lib)))

print('\n== ref designators already used, by prefix ==')
used = {}
for f in glob.glob(os.path.join(ROOT, 'generators', 'sheet_*.py')):
    src = open(f, encoding='utf-8').read()
    for m in re.finditer(r'["\'](R|C|L|U|J|SW|TP|Y|FB|D|Q)(\d{3,4})["\']', src):
        used.setdefault(m.group(1), set()).add(int(m.group(2)))
for p in sorted(used):
    mx = max(used[p])
    print(p, 'max', mx, 'gaps', [n for n in range(1, mx + 1) if n not in used[p]][:12])

print('\n== target pin coords (symbol space) ==')
for lib, ref in (('tusb320', 'TUSB320LAIRWBR'), ('tps2561', 'TPS2561DRCR'),
                 ('afc01_s40', 'AFC01-S40FCA-00'),
                 ('esd4e05', 'TPD4E05U06DQAR_C138714')):
    blocks = K.lib_blocks(lib)
    name = list(blocks)[0]
    pins = K.lib_pins(lib, name) if hasattr(K, 'lib_pins') else None
    print(lib, name, '->', pins)