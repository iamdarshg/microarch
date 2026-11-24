"""One-shot: stop claiming fields were autoplaced.

We place Reference/Value from the LIBRARY definition (lib_props), so
`(fields_autoplaced yes)` is a false claim: it tells KiCad the positions were
computed by the autoplacer, and the editor will happily re-autoplace on the next
field edit, destroying the layout we chose. The flag is optional, so it is
removed rather than set to `no` -- real hand-drawn symbols simply omit it.
"""
import io

P = "generators/kicad_sch.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''            "\\t\\t(fields_autoplaced yes)",\n'''
assert s.count(OLD) == 1, "fields_autoplaced line changed"
s = s.replace(OLD, "")
io.open(P, "w", encoding="utf-8").write(s)
print("patched: fields_autoplaced removed")
