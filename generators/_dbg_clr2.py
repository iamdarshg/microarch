import re
import sys

path = sys.argv[1] if len(sys.argv) > 1 else r'work/fc5.rpt'
L = open(path, encoding='utf-8', errors='replace').read().splitlines()
shown = 0
for i, l in enumerate(L):
    if not l.startswith('[clearance]'):
        continue
    print(l[:130])
    for j in range(i + 1, min(i + 8, len(L))):
        if L[j].startswith('['):
            break
        if '@(' in L[j]:
            print('    ', L[j].strip()[:120])
    shown += 1
    if shown >= 6:
        break