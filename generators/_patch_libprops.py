"""One-shot: make lib_props() indentation- and layout-agnostic.

WHY THIS MATTERS: `lib_props()` tells `comp()` where the LIBRARY wants the
Reference and Value drawn. When it returns `{}` the emitter falls back to a
generic right-side offset, which is what produced the overlapping
"U403 / TPS63070RNMR / Vin / L1" text inside the symbol body on sheet 04.

ROOT CAUSE: easyeda2kicad writes KiCad 6 format with 2-space indent and the
property name/value on their OWN lines:

    (property
      "Reference"
      "U"
      (id 0)
      (at 0 12.70 0)
      (effects (font (size 1.27 1.27) ) )
    )

The old regex demanded `(property "Name" "Value"` on one line and terminated
the effects block on a `\\n\\t\\t\\)` tab indent, so it matched NOTHING in any of
the 20 vendor libraries while silently returning an empty dict.

FIX: locate each `(property` and extract its balanced paren block, then read the
two leading quoted strings, the `(at ...)` and the hide flag inside that block.
Works for both KiCad 6 (2-space, split lines) and KiCad 9 (tab, inline) output.
"""
import io

P = "generators/kicad_sch.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''    blk = resolve_extends(libname, name)
    out = {}
    for m in re.finditer(
        r'\\(property "([^"]+)" "((?:[^"\\\\]|\\\\.)*)"\\s*'
        r"\\(at ([-\\d.]+) ([-\\d.]+) (\\d+)\\)\\s*"
        r"\\(effects(.*?)\\n\\t\\t\\)",
        blk,
        re.S,
    ):
        pname, _val, px, py, prot, eff = m.groups()
        hide = bool(re.search(r"\\(hide yes\\)", eff))
        out[pname] = (float(px), float(py), int(prot), hide)
    return out'''

NEW = '''    blk = resolve_extends(libname, name)
    out = {}
    for pb in _paren_blocks(blk, "property"):
        head = re.findall(r'"((?:[^"\\\\]|\\\\.)*)"', pb)
        if not head:
            continue
        pname = head[0]
        m = re.search(r"\\(at ([-\\d.]+) ([-\\d.]+) (\\d+)\\)", pb)
        if not m:
            continue
        px, py, prot = m.groups()
        # Reference/Value are never hidden in practice, but Footprint and
        # Datasheet usually are; honour whatever the library says.
        hide = bool(re.search(r"\\(hide yes\\)", pb))
        out[pname] = (float(px), float(py), int(prot), hide)
    return out'''

assert s.count(OLD) == 1, "lib_props body changed"
s = s.replace(OLD, NEW)

ANCHOR = "def lib_props(libname: str, name: str) -> dict:"
HELPER = '''def _paren_blocks(text: str, keyword: str):
    """Yield the balanced-paren body of every `(keyword ...)` in `text`.

    Needed because the vendor libraries and KiCad's own differ in whitespace and
    line breaks; a regex tuned to one layout silently matches nothing in the
    other (see lib_props docstring).
    """
    pat = "(" + keyword
    for m in re.finditer(re.escape(pat), text):
        i = m.start()
        depth = 0
        for j in range(i, len(text)):
            ch = text[j]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    yield text[i:j + 1]
                    break


'''
assert s.count(ANCHOR) == 1, "lib_props anchor changed"
s = s.replace(ANCHOR, HELPER + ANCHOR)

io.open(P, "w", encoding="utf-8").write(s)
print("patched: lib_props parses any indentation")
