"""One-shot: Sch.pin() must snap its origin exactly like comp() does.

THE BUG: `comp()` snaps `(x, y)` onto the 1.27 mm grid before emitting the
symbol, but `Sch.pin()` used the raw values it was given. Any caller that asked
"where does pin N land at (400.0, 60.0)?" got an answer for 400.0 while the
symbol was actually placed at 400.05 -- so the wire drawn from that answer was
0.05 mm off-grid and `wire()` rejected it:

    AssertionError: wire endpoint off grid: (397.46, 60.0)

This is a landmine for every sheet: it only bites when a placement coordinate
happens to be off-grid, so it will appear once per sheet at a random spot. The
fix belongs in pin(), not in each caller -- snapping is idempotent, so callers
that already snap are unaffected.
"""
import io

P = "generators/kicad_sch.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''        libname, name = lib_id.split(":", 1)
        g = pin_geometry(libname, name)
        if number not in g:
            raise KeyError(f"{lib_id} has no pin {number}: {sorted(g)}")
        ox, oy = g[number]
        dx, dy = xform(ox, oy, rot, mirror)
        return round(x + dx, 4), round(y + dy, 4)'''
NEW = '''        libname, name = lib_id.split(":", 1)
        g = pin_geometry(libname, name)
        if number not in g:
            raise KeyError(f"{lib_id} has no pin {number}: {sorted(g)}")
        # Snap exactly as comp() does, or the answer describes a symbol at a
        # position where the symbol was NOT placed (see module history: a
        # 0.05 mm disagreement produced an off-grid wire assertion).
        x, y = snap(x), snap(y)
        ox, oy = g[number]
        dx, dy = xform(ox, oy, rot, mirror)
        return round(x + dx, 4), round(y + dy, 4)'''
assert s.count(OLD) == 1, "Sch.pin body changed"
io.open(P, "w", encoding="utf-8").write(s.replace(OLD, NEW))
print("patched: Sch.pin snaps like comp")
