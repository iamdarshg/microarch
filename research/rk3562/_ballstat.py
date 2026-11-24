import json, collections
p = r'D:\codeporjects\small-board\research\rk3562\ball_map.json'
bm = json.load(open(p))
c = collections.Counter(b['zone'] for b in bm)
print('total', len(bm), dict(c))
pads = collections.Counter(b.get('pad') for b in bm)
print('pad dia values', dict(pads))
# pitch check per zone
for z in c:
    xs = sorted({b['x'] for b in bm if b['zone'] == z})
    ys = sorted({b['y'] for b in bm if b['zone'] == z})
    if len(xs) > 1:
        dx = round(min(b-a for a, b in zip(xs, xs[1:])), 3)
    else:
        dx = None
    print(z, 'cols', len(xs), 'rows', len(ys), 'min dx', dx,
          'x range', (xs[0], xs[-1]) if xs else None, 'y range', (ys[0], ys[-1]) if ys else None)
cl = collections.Counter(b['cls'] for b in bm)
print('class counts', dict(cl))
# inner zone rows
inner = {b['row'] for b in bm if b['zone'] == 'inner'}
print('inner rows', sorted(inner))
outer = {b['row'] for b in bm if b['zone'] == 'outer'}
print('outer row count', len(outer))
