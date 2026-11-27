import sys, re, glob
sys.path.insert(0, 'generators')
import libs, kicad_sch as K
import nets

u = K.pin_units('small-board', 'RK3562')
nm = K.pin_names('small-board', 'RK3562')

src = ''
for f in glob.glob('generators/sheet_*.py'):
    src += open(f, encoding='utf-8').read()
used = set(m.group(1) for m in re.finditer(r'["\']([0-9]?[A-Z]{1,2}[0-9]{1,2})["\']', src))

rows = []
for un in sorted(u):
    for b in sorted(u[un]):
        n = nm.get(b, '')
        if nets.is_ground(n) or nets.rail_for(n):
            continue
        if b in used:
            continue
        rows.append((un, b, n))

print('free SIGNAL balls:', len(rows))
for un, b, n in rows:
    print('unit%-3d %-6s %s' % (un, b, n))