import re

import sys

L = open(sys.argv[1] if len(sys.argv) > 1 else r'kicad/small-board/prune_clear.rpt',
         encoding='utf-8', errors='replace').read().splitlines()
n = 0
for i, l in enumerate(L):
    if l.startswith('[clearance]'):
        a = re.search(r'actual ([0-9.]+) mm', l)
        if not a or float(a.group(1)) >= 0.09:
            continue
        n += 1
        print(l[:120])
        for j in range(i + 1, min(i + 6, len(L))):
            if L[j].startswith('['):
                break
            if '@(' in L[j]:
                print('   ', L[j].strip()[:130])
print('total', n)
if n == 0:
    for i, l in enumerate(L):
        if l.startswith('[clearance]'):
            print(l[:120])
            for j in range(i + 1, min(i + 6, len(L))):
                if L[j].startswith('['):
                    break
                if '@(' in L[j]:
                    print('   ', L[j].strip()[:130])
            break