"""Choose the 16 free GPIO balls for EXP_GPIO_A0..A7 / B0..B7."""
import json
import re
import sys
import glob
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'generators'))
import libs          # noqa: F401
import kicad_sch as K
import nets

GPIO_RE = re.compile(r"GPIO(\d)_([A-D])(\d)(?:_(\w+))?")

u = K.pin_units('small-board', 'RK3562')
nm = K.pin_names('small-board', 'RK3562')

src = ''
for f in glob.glob(os.path.join(ROOT, 'generators', 'sheet_*.py')):
    src += open(f, encoding='utf-8').read()
used = set(m.group(1) for m in re.finditer(r'["\']([0-9]?[A-Z]{1,2}[0-9]{1,2})["\']', src))

balls = json.load(open(os.path.join(ROOT, 'research', 'rk3562', 'ball_map.json'),
                       encoding='utf-8'))

port_of = {}
for b in balls:
    if b['ball'] not in nm:
        continue
    m = GPIO_RE.search(b.get('pin') or '')
    if not m:
        continue
    port_of[b['ball']] = ('GPIO%s_%s%s' % (m.group(1), m.group(2), m.group(3)),
                          b.get('cls'), b.get('pin'))

rows = []
for un in sorted(u):
    for ball in sorted(u[un]):
        n = nm.get(ball, '')
        if ball not in port_of:
            continue
        if nets.is_ground(n) or nets.rail_for(n):
            continue
        if ball in used:
            continue
        gname, cls, pin = port_of[ball]
        rows.append((un, ball, gname, cls, n, pin))

print('free GPIO-alias balls:', len(rows))
for un, ball, gname, cls, n, pin in sorted(rows, key=lambda r: r[2]):
    print('unit%-3d %-6s %-10s %-8s %-22s %s' % (un, ball, gname, cls, n, pin[:65]))