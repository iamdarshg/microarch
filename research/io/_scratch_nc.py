"""Authoritative free-ball set = every ball appearing in an *NC tuple*.

That is the only honest definition: a ball not in any netmap and not in an NC
tuple would have made Part.wire() assert, so "in an NC tuple" == "deliberately
unused". Anything else is wired to a real net.
"""
import ast
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'generators'))
import libs          # noqa: F401
import kicad_sch as K
import nets

GPIO_RE = re.compile(r"GPIO(\d)_([A-D])(\d)(?:_(\w+))?")

u = K.pin_units('small-board', 'RK3562')
nm = K.pin_names('small-board', 'RK3562')

allballs = set()
unit_of = {}
for un in u:
    for b in u[un]:
        allballs.add(b)
        unit_of[b] = un

# Every string literal that names a ball, anywhere in the generators.
nc_balls = set()
netmap_balls = set()
for f in glob.glob(os.path.join(ROOT, 'generators', 'sheet_*.py')):
    src = open(f, encoding='utf-8').read()
    tree = ast.parse(src)
    for node in ast.walk(tree):
        # nc=(...) or nc=[...] keyword
        if isinstance(node, ast.Call):
            for kw in node.keywords:
                if kw.arg == 'nc':
                    for elt in ast.walk(kw.value):
                        if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                            if elt.value in allballs:
                                nc_balls.add(elt.value)
            # netmaps: dict literals passed positionally
            for arg in node.args:
                if isinstance(arg, ast.Dict):
                    for k in arg.keys:
                        if isinstance(k, ast.Constant) and isinstance(k.value, str):
                            if k.value in allballs:
                                netmap_balls.add(k.value)
        # module-level tuples/lists of balls assigned to names containing NC
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and 'NC' in t.id.upper():
                    for elt in ast.walk(node.value):
                        if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                            if elt.value in allballs:
                                nc_balls.add(elt.value)

print('balls in symbol        :', len(allballs))
print('balls seen in an NC tup:', len(nc_balls))
print('balls seen in a netmap :', len(netmap_balls))
print('neither                :', len(allballs - nc_balls - netmap_balls))

rows = []
balls_json = json.load(open(os.path.join(ROOT, 'research', 'rk3562',
                                        'ball_map.json'), encoding='utf-8'))
pin_of = {b['ball']: (b.get('pin') or '', b.get('cls')) for b in balls_json}
for b in sorted(nc_balls):
    n = nm.get(b, '')
    if nets.is_ground(n) or nets.rail_for(n):
        continue
    pin, cls = pin_of.get(b, ('', ''))
    m = GPIO_RE.search(pin)
    gname = ('GPIO%s_%s%s' % m.groups()[:3]) if m else '-'
    rows.append((unit_of[b], b, gname, cls, n, pin))

print('\nNC SIGNAL balls:', len(rows))
for un, b, gname, cls, n, pin in sorted(rows, key=lambda r: (r[2] == '-', r[2])):
    print('unit%-3d %-6s %-10s %-8s %-24s %s' % (un, b, gname, cls, n, pin[:65]))