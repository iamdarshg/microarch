"""One-shot patch: carry the owner net on every hole record.

Why: `unblock_via_disc` must not let a net's OWN fanout via block its own
escape, but the hole list was (x, y, r) with no net, so the check had nothing to
compare against and `via_ok` stayed 0 at the start pad of every lane.
"""
import ast
import io

P = r"generators\route_short.py"
s = io.open(P, encoding="utf-8").read()
orig = s

# 1. signature gains `net`
old = "def unblock_via_disc(self, cx, cy, r, keep=(), holes=()):"
new = "def unblock_via_disc(self, cx, cy, r, keep=(), holes=(), net=None):"
assert s.count(old) == 1
s = s.replace(old, new, 1)

# 2. pad holes carry an empty net (a pad drill is never the router's own via)
old = """holes.append((pos.x / MM, pos.y / MM,
                              (p.GetDrillSize().x / MM) / 2.0))"""
new = """holes.append((pos.x / MM, pos.y / MM,
                              (p.GetDrillSize().x / MM) / 2.0, ""))"""
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new, 1)

# 3. via holes carry their net
old = "holes.append((vx, vy, dia / 2.0))"
new = "holes.append((vx, vy, dia / 2.0, vnm))"
assert s.count(old) == 1
s = s.replace(old, new, 1)

# 4. every 3-tuple consumer tolerates the 4th field
old = "for (hx, hy, hr) in holes:"
new = "for (hx, hy, hr, *_r) in holes:"
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new, 1)

# verify()'s hole check only needs x, y, r
old = "for (hx, hy, hr) in hole_blockers:"
new = "for (hx, hy, hr, *_r) in hole_blockers:"
assert s.count(old) == 1
s = s.replace(old, new, 1)

# 5. pass the net at the call site
old = "keep=hard[pcbnew.F_Cu], holes=holes)"
new = "keep=hard[pcbnew.F_Cu], holes=holes, net=nm)"
assert s.count(old) == 1
s = s.replace(old, new, 1)

ast.parse(s)
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("patched, syntax ok, %d -> %d bytes" % (len(orig), len(s)))