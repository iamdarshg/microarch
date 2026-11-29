"""One-shot patch: `verify()` must not reject a lane for landing on its OWN via.

Symptom it fixes: after the via mask was opened, A* found a path and the exact
checker then refused it with `verify:hole` — because the lane's own fanout via is
in the hole list, and a route that starts at a ball which already has a
via-in-pad must coincide with that drill, not avoid it.
"""
import ast
import io

P = r"generators\route_short.py"
s = io.open(P, encoding="utf-8").read()
orig = s

old = """            for (hx, hy, hr, *_r) in hole_blockers:
                if math.hypot(hx - ax, hy - ay) < hr + VIA_DIA / 2 + CLR:
                    return False, "hole\""""
new = """            for (hx, hy, hr, *_r) in hole_blockers:
                hnet = _r[0] if _r else ""
                # A hole on the SAME net is either this lane's own fanout via (which
                # the route is expected to start from) or another via of the same
                # net it is entitled to join. Only a FOREIGN drill is a conflict.
                if hnet and hnet == net:
                    continue
                if math.hypot(hx - ax, hy - ay) < hr + VIA_DIA / 2 + CLR:
                    return False, "hole\""""
assert s.count(old) == 1
s = s.replace(old, new, 1)

ast.parse(s)
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("patched, syntax ok, %d -> %d bytes" % (len(orig), len(s)))