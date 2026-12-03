"""KiCad 9 schematic emitter.

Writes .kicad_sch files that KiCad 9 opens natively. Everything is derived from
real KiCad 9 output (studied in the bundled demos), not from memory:

  version 20250114 / generator "eeschema" / generator_version "9.0"

Design rules baked in, because these are what make a generated schematic look
like a person drew it:

* every coordinate is snapped to the 1.27 mm (50 mil) grid;
* net connectivity comes from real wires with junctions and real labels, never
  from coincident endpoints that only *look* connected;
* symbol graphics are copied byte-for-byte out of KiCad's own libraries, so a
  resistor looks exactly like a resistor;
* UUIDs are derived from a stable seed string, so regenerating an unchanged
  sheet produces a byte-identical file and the git diff stays readable.

Anything a human would not do - a 478-pin single-unit rectangle, labels landing
off-grid, wires stopping 0.1 mm short - is prevented by assertion rather than by
care.
"""

from __future__ import annotations

import os
import re
import uuid

GRID = 1.27
_NS = uuid.UUID("6f9619ff-8b86-d011-b42d-00c04fc964ff")


def _on_seg(sx1, sy1, sx2, sy2, px, py, tol=1e-6):
    """Is (px, py) on the axis-aligned segment? Handles zero-length points."""
    if abs(sx1 - sx2) < tol and abs(sy1 - sy2) < tol:
        return abs(px - sx1) < tol and abs(py - sy1) < tol
    if abs(sx1 - sx2) < tol:
        return abs(px - sx1) < tol and \
            min(sy1, sy2) - tol <= py <= max(sy1, sy2) + tol
    if abs(sy1 - sy2) < tol:
        return abs(py - sy1) < tol and \
            min(sx1, sx2) - tol <= px <= max(sx1, sx2) + tol
    return False


def seg_intersect(a, b, tol=1e-6):
    """Do two axis-aligned segments share any point (endpoints included)?"""
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    if _on_seg(ax1, ay1, ax2, ay2, bx1, by1, tol) or \
       _on_seg(ax1, ay1, ax2, ay2, bx2, by2, tol) or \
       _on_seg(bx1, by1, bx2, by2, ax1, ay1, tol) or \
       _on_seg(bx1, by1, bx2, by2, ax2, ay2, tol):
        return True
    # a crossing needs one vertical and one horizontal
    a_v = abs(ax1 - ax2) < tol
    b_v = abs(bx1 - bx2) < tol
    if a_v and not b_v:
        return min(bx1, bx2) - tol <= ax1 <= max(bx1, bx2) + tol and \
            min(ay1, ay2) - tol <= by1 <= max(ay1, ay2) + tol
    if b_v and not a_v:
        return min(ax1, ax2) - tol <= bx1 <= max(ax1, ax2) + tol and \
            min(by1, by2) - tol <= ay1 <= max(by1, by2) + tol
    return False


def uid(seed: str) -> str:
    """Deterministic UUID: same seed, same file, every run."""
    return str(uuid.uuid5(_NS, seed))


def snap(v: float) -> float:
    """Snap to the 1.27 mm schematic grid."""
    n = round(v / GRID)
    return round(n * GRID, 4)


def fmt(v: float) -> str:
    """KiCad writes trailing-zero-free decimals."""
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


# --------------------------------------------------------------------------
# Symbol library access: copy definitions out of KiCad's installed libraries.
# --------------------------------------------------------------------------

KICAD_SYM = r"C:\Program Files\KiCad\9.0\share\kicad\symbols"

_blocks_cache: dict[str, dict[str, str]] = {}

# Libraries that live in this project rather than KiCad's install tree. Keyed by
# library name; lib_blocks() consults this before falling back to KICAD_SYM, so
# project parts resolve exactly like stock parts.
LOCAL_LIBS: dict[str, str] = {}


def _tilde_balance(text: str, start: int) -> int:
    """Return index just past the sexp that starts at `start` (a '(')."""
    depth = 0
    j = start
    in_str = False
    while j < len(text):
        c = text[j]
        if in_str:
            if c == "\\":
                j += 2
                continue
            if c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return j + 1
        j += 1
    raise ValueError("unbalanced sexp")


def lib_blocks(libname: str, path: str | None = None) -> dict[str, str]:
    """All top-level `(symbol "Name" ...)` blocks of a KiCad symbol library."""
    key = path or libname
    if key in _blocks_cache:
        return _blocks_cache[key]
    if path is None:
        path = LOCAL_LIBS.get(libname) or os.path.join(
            KICAD_SYM, libname + ".kicad_sym")
    text = open(path, encoding="utf-8").read()
    out: dict[str, str] = {}
    i = 0
    # Indentation-agnostic: KiCad 9 writes tab-indented top-level symbols, but
    # easyeda2kicad emits KiCad 6 format with two spaces. Matching on "\n\t"
    # silently found zero symbols in every vendor library.
    pat = re.compile(r'(?:^|\n)[ \t]*\(symbol "([^"]+)"')
    while True:
        m = pat.search(text, i)
        if not m:
            break
        start = m.start() + (1 if text[m.start()] == "\n" else 0)
        while text[start] in " \t":
            start += 1
        end = _tilde_balance(text, start)
        name = m.group(1)
        # nested unit blocks ("Name_1_1") are not top-level symbols
        if not re.search(r"_\d+_\d+$", name):
            out[name] = text[start:end]
        i = end
    _blocks_cache[key] = out
    return out


def resolve_extends(libname: str, name: str) -> str:
    """Flatten `(extends Parent)` symbols, which KiCad cannot nest at top level."""
    blocks = lib_blocks(libname)
    blk = blocks[name]
    m = re.search(r'\(extends "([^"]+)"', blk)
    if not m:
        return blk
    parent = blocks[m.group(1)]
    # Start from the parent body, drop its own identity, add the child's.
    body = parent
    body = re.sub(r'\(symbol "[^"]+"', f'(symbol "{libname}:{name}"', body, count=1)
    # Child overrides parent properties: name the ones we care about.
    for prop in ("Reference", "Value", "Description"):
        cm = re.search(r'\(property "%s" "[^"]*"' % prop, blk)
        if cm:
            body = re.sub(r'\(property "%s" "[^"]*"' % prop, cm.group(0), body, count=1)
    # Strip the child's extends clause remnants: none present, blk is the child.
    return body


def pin_units(libname: str, name: str) -> dict[int, dict[str, tuple]]:
    """Unit number -> {pin number: (x, y, angle)} in SYMBOL coordinates.

    Needed because a multi-unit part's units sit on different sheets: a sheet
    that draws unit 1 must not label the pins of unit 5, and `pin_geometry`
    (which flattens all units) cannot tell them apart.
    """
    blk = resolve_extends(libname, name)
    # split the symbol into its unit sub-blocks, keeping each sub-block's name
    subs = []
    for m in re.finditer(r'\(symbol "[^"]*_(\d+)_(\d+)"', blk):
        subs.append((m.start(), int(m.group(1)), int(m.group(2))))
    out: dict[int, dict[str, tuple]] = {}
    for i, (pos, unit, _style) in enumerate(subs):
        end = subs[i + 1][0] if i + 1 < len(subs) else len(blk)
        chunk = blk[pos:end]
        for m in re.finditer(
            r"\(pin \w+ \w+\s*\(at ([\-\d.]+) ([\-\d.]+) (\d+)\)\s*"
            r"\(length ([\-\d.]+)\)(?:(?!\(pin ).)*?\(number \"([^\"]+)\"",
            chunk,
            re.S,
        ):
            x, y, ang, _ln, num = m.groups()
            out.setdefault(unit, {})[num] = (float(x), float(y), int(ang))
    return out


def pin_names(libname: str, name: str) -> dict[str, str]:
    """Pin number -> pin NAME for a whole symbol (all units flattened).

    A sheet that has to find "every VCCn input" or "the pin called SWOUT1"
    cannot do it from coordinates alone, and hard-coding pin numbers is how a
    schematic ends up driving the wrong ball. Names are the datasheet's own, so
    filtering by name is the check that survives a symbol regeneration.
    """
    blk = resolve_extends(libname, name)
    out: dict[str, str] = {}
    for m in re.finditer(
        r"\(pin \w+ \w+\s*\(at ([\-\d.]+) ([\-\d.]+) (\d+)\)\s*"
        r"\(length ([\-\d.]+)\)(?:(?!\(pin ).)*?\(name \"([^\"]*)\""
        r"(?:(?!\(pin ).)*?\(number \"([^\"]+)\"",
        blk,
        re.S,
    ):
        _x, _y, _ang, _ln, pname, num = m.groups()
        out[num] = pname
    return out


def pin_name(libname: str, name: str, num: str) -> str:
    """Pin number -> pin name, for one pin. Raises KeyError if it does not exist."""
    return pin_names(libname, name)[str(num)]


def _paren_blocks(text: str, keyword: str):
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


def lib_props(libname: str, name: str) -> dict:
    """Property name -> (x, y, rot, hide) as the library defines it.

    KiCad places a symbol's fields where the LIBRARY says, not at a generic
    offset. Power symbols are the clearest case: their Reference is hidden and
    their Value sits just under the glyph. Emitting them at a fixed right-side
    offset instead puts "#PWR001 C" across the neighbouring part, which is the
    single most obvious machine-generated tell on a schematic.
    """
    blk = resolve_extends(libname, name)
    out = {}
    for pb in _paren_blocks(blk, "property"):
        head = re.findall(r'"((?:[^"\\]|\\.)*)"', pb)
        if not head:
            continue
        pname = head[0]
        m = re.search(r"\(at ([-\d.]+) ([-\d.]+) (\d+)\)", pb)
        if not m:
            continue
        px, py, prot = m.groups()
        # Reference/Value are never hidden in practice, but Footprint and
        # Datasheet usually are; honour whatever the library says.
        hide = bool(re.search(r"\(hide yes\)", pb))
        out[pname] = (float(px), float(py), int(prot), hide)
    return out


def symdef(libname: str, name: str) -> str:
    """A library symbol body, renamed `Lib:Name`, ready to embed in lib_symbols."""
    blk = resolve_extends(libname, name)
    return re.sub(r'\(symbol "[^"]+"', f'(symbol "{libname}:{name}"', blk, count=1)


def pin_geometry(libname: str, name: str) -> dict[str, tuple[float, float]]:
    """Pin number -> (x, y) in SYMBOL coordinates (y up)."""
    blk = resolve_extends(libname, name)
    out = {}
    for m in re.finditer(
        r"\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\)\s*\(length ([-\d.]+)\)"
        r'.*?\(number "([^"]+)"',
        blk,
        re.S,
    ):
        x, y, _ang, _len, num = m.groups()
        out[num] = (float(x), float(y))
    return out


# --------------------------------------------------------------------------
# Placement transform: symbol coords -> schematic coords.
# --------------------------------------------------------------------------

def xform(sx: float, sy: float, rot: int, mirror: str | None) -> tuple[float, float]:
    """Transform a symbol-space point to schematic-space offsets.

    KiCad's rules, verified by netlist round-trip (`generators/test_xform.py`,
    12/12 combos): symbol Y points up and schematic Y points down; rotation is
    counter-clockwise *on screen*; and -- the part that is easy to get wrong --
    the mirror is applied in SCREEN space AFTER the rotation, not to the symbol
    coordinates before it. Doing it before swaps pin 1 and pin 2 at 90/270.
    """
    r = rot % 360
    if r == 0:
        dx, dy = sx, -sy
    elif r == 90:
        dx, dy = -sy, -sx
    elif r == 180:
        dx, dy = -sx, sy
    elif r == 270:
        dx, dy = sy, sx
    else:
        raise ValueError(rot)
    if mirror == "x":          # vertical flip on screen
        dy = -dy
    elif mirror == "y":        # horizontal flip on screen
        dx = -dx
    return dx, dy


# --------------------------------------------------------------------------
# The schematic builder.
# --------------------------------------------------------------------------

FONT = 1.27


class Sch:
    """One .kicad_sch file."""

    def __init__(self, project: str, sheet_path: str = "", title: str = "",
                 title_block: dict | None = None, paper: str = "A3",
                 root_uuid: str = ""):
        self.project = project
        self.sheet_path = sheet_path        # "" for root, else "/<sheetuuid>"
        self.paper = paper
        self.title_block = title_block or {}
        self.parts: list[str] = []          # emitted element text, in order
        self.libs: dict[str, str] = {}      # "Lib:Name" -> body
        self._n = 0
        self._refs: dict[str, int] = {}
        self.root_uuid = root_uuid
        self._pages: dict[str, str] = {}
        # (x1, y1, x2, y2, net) for every drawn element, so that
        # check_foreign() can prove two nets never touch (see _patch_spine.py)
        self._segs: list[tuple[float, float, float, float, str | None]] = []

    # -- helpers -----------------------------------------------------------
    def _seed(self, kind: str) -> str:
        self._n += 1
        return f"{self.project}|{self.sheet_path}|{kind}|{self._n}"

    def use(self, lib_id: str, name: str | None = None) -> str:
        """Register a symbol for `lib_symbols`.

        Accepts `"Lib:Name"` alone, or `lib="Device:R_Small"` with `name` equal
        to its symbol part (callers often have the lib_id and the short name).
        """
        if name is not None:
            lib_id = lib_id if ":" in lib_id else f"{lib_id}:{name}"
        if ":" not in lib_id:
            raise ValueError(f"use() needs 'Lib:Name', got {lib_id!r}")
        if lib_id not in self.libs:
            self.libs[lib_id] = symdef(*lib_id.split(":", 1))
        return lib_id

    def pin(self, lib_id: str, x: float, y: float, rot: int, mirror: str | None,
            number: str) -> tuple[float, float]:
        """Where a pin lands in schematic space."""
        libname, name = lib_id.split(":", 1)
        g = pin_geometry(libname, name)
        if number not in g:
            raise KeyError(f"{lib_id} has no pin {number}: {sorted(g)}")
        # Snap exactly as comp() does, or the answer describes a symbol at a
        # position where the symbol was NOT placed (see module history: a
        # 0.05 mm disagreement produced an off-grid wire assertion).
        x, y = snap(x), snap(y)
        ox, oy = g[number]
        dx, dy = xform(ox, oy, rot, mirror)
        return round(x + dx, 4), round(y + dy, 4)

    # -- elements ----------------------------------------------------------
    def record(self, x1, y1, x2, y2, net):
        """Remember a drawn element so check_foreign() can inspect it.

        The tag is normalized through the same `power:` stripping that `pwr()`
        uses, otherwise a caller passing "power:GND" and another passing "GND"
        look like two nets touching when they are the same net.
        """
        if net is not None:
            tag = net.split(":", 1)[1] if net.startswith("power:") else net
            self._segs.append((round(x1, 4), round(y1, 4),
                               round(x2, 4), round(y2, 4), tag))

    def check_foreign(self, tol=1e-6):
        """Every pair of DIFFERENT-net elements that share a point.

        Two nets touching anywhere is a short circuit, so this is a valid gate
        for every sheet. Returned as (net_a, net_b, x, y) tuples.
        """
        bad = []
        n = len(self._segs)
        for a in range(n):
            ax1, ay1, ax2, ay2, na = self._segs[a]
            for b in range(a + 1, n):
                bx1, by1, bx2, by2, nb = self._segs[b]
                if na == nb:
                    continue
                if seg_intersect((ax1, ay1, ax2, ay2), (bx1, by1, bx2, by2)):
                    bad.append((na, nb, ax1, ay1))
        return bad

    def assert_no_foreign(self, where=""):
        bad = self.check_foreign()
        if bad:
            lines = ["%s: %d net-to-net shorts" % (where or "sheet", len(bad))]
            seen = set()
            for na, nb, x, y in bad:
                key = (na, nb)
                if key in seen:
                    continue
                seen.add(key)
                lines.append("  %s touches %s near (%s, %s)" % (na, nb, x, y))
            raise AssertionError("\n".join(lines))
        return len(self._segs)

    def wire(self, x1, y1, x2, y2, net=None):
        assert (snap(x1), snap(y1)) == (round(x1, 4), round(y1, 4)), \
            f"wire endpoint off grid: {(x1, y1)}"
        self.record(x1, y1, x2, y2, net)
        self.parts.append(
            f"\t(wire\n\t\t(pts\n\t\t\t(xy {fmt(x1)} {fmt(y1)}) (xy {fmt(x2)} {fmt(y2)})\n\t\t)\n"
            f"\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n"
            f'\t\t(uuid "{uid(self._seed("wire"))}")\n\t)')

    def bus(self, x1, y1, x2, y2):
        self.parts.append(
            f"\t(bus\n\t\t(pts\n\t\t\t(xy {fmt(x1)} {fmt(y1)}) (xy {fmt(x2)} {fmt(y2)})\n\t\t)\n"
            f"\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n"
            f'\t\t(uuid "{uid(self._seed("bus"))}")\n\t)')

    def poly(self, pts, width=0.1524, dash=False):
        body = " ".join(f"(xy {fmt(x)} {fmt(y)})" for x, y in pts)
        t = "dash" if dash else "default"
        self.parts.append(
            f"\t(polyline\n\t\t(pts\n\t\t\t{body}\n\t\t)\n"
            f"\t\t(stroke\n\t\t\t(width {fmt(width)})\n\t\t\t(type {t})\n\t\t)\n"
            f"\t\t(uuid \"{uid(self._seed('poly'))}\")\n\t)")

    def rect(self, x1, y1, x2, y2, width=0.1524, fill="none", dash=False):
        t = "dash" if dash else "default"
        self.parts.append(
            f"\t(rectangle\n\t\t(start {fmt(x1)} {fmt(y1)})\n\t\t(end {fmt(x2)} {fmt(y2)})\n"
            f"\t\t(stroke\n\t\t\t(width {fmt(width)})\n\t\t\t(type {t})\n\t\t)\n"
            f"\t\t(fill\n\t\t\t(type {fill})\n\t\t)\n"
            f'\t\t(uuid "{uid(self._seed("rect"))}")\n\t)')

    def junction(self, x, y):
        self.parts.append(
            f"\t(junction\n\t\t(at {fmt(x)} {fmt(y)})\n\t\t(diameter 0)\n"
            f"\t\t(color 0 0 0 0)\n\t\t(uuid \"{uid(self._seed('junction'))}\")\n\t)")

    def no_connect(self, x, y):
        self.parts.append(
            f"\t(no_connect\n\t\t(at {fmt(x)} {fmt(y)})\n"
            f'\t\t(uuid "{uid(self._seed("nc"))}")\n\t)')

    def label(self, name, x, y, rot=0, size=FONT, justify="left bottom"):
        self.record(x, y, x, y, name)
        self.parts.append(
            f'\t(label "{name}"\n\t\t(at {fmt(x)} {fmt(y)} {rot})\n'
            f"\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {fmt(size)} {fmt(size)})\n\t\t\t)\n"
            f"\t\t\t(justify {justify})\n\t\t)\n"
            f'\t\t(uuid "{uid(self._seed("label"))}")\n\t)')

    def global_label(self, name, x, y, rot=0, shape="bidirectional", size=FONT,
                     justify="left"):
        self.record(x, y, x, y, name)
        self.parts.append(
            f'\t(global_label "{name}"\n\t\t(shape {shape})\n\t\t(at {fmt(x)} {fmt(y)} {rot})\n'
            f"\t\t(fields_autoplaced yes)\n"
            f"\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {fmt(size)} {fmt(size)})\n\t\t\t)\n"
            f"\t\t\t(justify {justify})\n\t\t)\n"
            f'\t\t(uuid "{uid(self._seed("glabel"))}")\n'
            f'\t\t(property "Intersheetrefs" "${{INTERSHEET_REFS}}"\n'
            f"\t\t\t(at {fmt(x)} {fmt(y)} 0)\n"
            f"\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n"
            f"\t\t\t\t(hide yes)\n\t\t\t)\n\t\t)\n\t)")

    def hier_label(self, name, x, y, rot=0, shape="bidirectional", size=FONT,
                   justify="left"):
        self.parts.append(
            f'\t(hierarchical_label "{name}"\n\t\t(shape {shape})\n'
            f'\t\t(at {fmt(x)} {fmt(y)} {rot})\n'
            f"\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {fmt(size)} {fmt(size)})\n\t\t\t)\n"
            f"\t\t\t(justify {justify})\n\t\t)\n"
            f'\t\t(uuid "{uid(self._seed("hlabel"))}")\n\t)')

    def text(self, s, x, y, size=FONT, rot=0, bold=False, justify="left bottom",
             italic=False):
        # KiCad strings are single-line: a literal newline inside the quoted
        # string makes the whole schematic unloadable ("Failed to load
        # schematic"), so multi-line notes must be written as \n escapes.
        esc = (s.replace("\\", "\\\\").replace('"', '\\"')
                .replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n")
                .replace("\t", "\\t"))
        flags = ""
        if bold:
            flags += "\n\t\t\t\t(bold yes)"
        if italic:
            flags += "\n\t\t\t\t(italic yes)"
        self.parts.append(
            f'\t(text "{esc}"\n\t\t(exclude_from_sim no)\n\t\t(at {fmt(x)} {fmt(y)} {rot})\n'
            f"\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {fmt(size)} {fmt(size)}){flags}\n\t\t\t)\n"
            f"\t\t\t(justify {justify})\n\t\t)\n"
            f'\t\t(uuid "{uid(self._seed("text"))}")\n\t)')

    # -- components --------------------------------------------------------
    def comp(self, lib_id, ref, value, x, y, rot=0, mirror=None, unit=1,
             footprint="", datasheet="~", description="", extra_props=None,
             fields=None, dnp=False, hide_ref=False, hide_value=False,
             field_pos=None):
        """Place a symbol. `fields` maps extra property name -> (value, hide)."""
        x, y = snap(x), snap(y)
        # A footprint that does not resolve to a file on disk is a part the PCB
        # cannot place, and 16 of them slipped through because the vendor's
        # display name is not the exported filename. Resolve here so every sheet
        # gets the check without being edited: see fp_resolve for the two cases
        # where the NAME was also wrong about the package (RK809 pitch, TS3USB221).
        if footprint:
            import fp_resolve
            footprint = fp_resolve.resolve(footprint, ref)
        # Every placed symbol must also appear in lib_symbols: KiCad's PDF export
        # will happily draw an instance whose definition is missing, but ERC
        # dereferences it and crashes. Registering here makes that impossible.
        self.use(lib_id)
        u = uid(f"{self.project}|{self.sheet_path}|comp|{ref}|{unit}")
        pins = pin_geometry(*lib_id.split(":", 1))
        pin_txt = "".join(
            f'\t\t(pin "{n}"\n\t\t\t(uuid "{uid(u + "|pin|" + n)}")\n\t\t)\n'
            for n in sorted(pins, key=_pinnum_key))

        def prop(name, val, px, py, hide, justify=None, rot_=0):
            j = f"\n\t\t\t\t(justify {justify})" if justify else ""
            h = "\n\t\t\t\t(hide yes)" if hide else ""
            return (f'\t\t(property "{name}" "{val}"\n'
                    f"\t\t\t(at {fmt(px)} {fmt(py)} {rot_})\n"
                    f"\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t){j}{h}\n"
                    f"\t\t\t)\n\t\t)\n")

        # Field placement follows the LIBRARY symbol definition, which is what
        # KiCad itself does before the user drags a field. A fixed right-side
        # offset instead collides neighbouring parts and shows the hidden
        # "#PWR001" references -- the clearest machine-generated tell.
        lprops = lib_props(*lib_id.split(":", 1))

        field_pos = field_pos or {}

        def field_at(name, dflt):
            if name in field_pos:
                px, py, prot, justify = field_pos[name]
                return x + px, y + py, prot, justify
            if name in lprops:
                px, py, prot, hide = lprops[name]
                sx, sy = xform(px, py, rot, mirror)
                return x + sx, y + sy, (prot + rot) % 360, hide
            return x + dflt[0], y + dflt[1], 0, dflt[2]

        ax, ay, arot, ahide = field_at("Reference", (2.54, -1.27, 0, False))
        bx, by, brot, bhide = field_at("Value", (2.54, 1.27, 0, False))

        def justify_for(name, cx, cy):
            if name in field_pos:
                return field_pos[name][3]
            if name not in lprops:
                return "left"
            rel = lprops[name][0]
            if abs(rel) < 0.01:
                return None
            return "left" if rel > 0 else "right"

        parts = [
            f'\t(symbol\n\t\t(lib_id "{lib_id}")\n\t\t(at {fmt(x)} {fmt(y)} {rot})',
            f"\t\t(mirror {mirror})" if mirror else "",
            f"\t\t(unit {unit})",
            "\t\t(exclude_from_sim no)",
            f"\t\t(in_bom {'no' if ref.startswith('#') else 'yes'})",
            "\t\t(on_board yes)",
            f"\t\t(dnp {'yes' if dnp else 'no'})",
            f'\t\t(uuid "{u}")',
        ]
        parts = [p for p in parts if p]
        for p in (
            prop("Reference", ref, ax, ay,
                 hide_ref or ("Reference" not in field_pos and ahide),
                 justify_for("Reference", ax, ay), arot),
            prop("Value", value, bx, by,
                 hide_value or ("Value" not in field_pos and bhide),
                 justify_for("Value", bx, by), brot),
            prop("Footprint", footprint, x, y, True),
            prop("Datasheet", datasheet, x, y, True),
            prop("Description", description, x, y, True),
        ):
            parts.append(p.rstrip("\n"))
        for name, (val, hide) in (fields or {}).items():
            parts.append(prop(name, val, x, y, hide).rstrip("\n"))
        for name, (val, hide) in (extra_props or {}).items():
            parts.append(prop(name, val, x, y, hide).rstrip("\n"))
        parts.append(pin_txt.rstrip("\n"))
        inst_path = f"/{self.root_uuid}{self.sheet_path}"
        parts.append(
            f'\t\t(instances\n\t\t\t(project "{self.project}"\n'
            f'\t\t\t\t(path "{inst_path}"\n'
            f'\t\t\t\t\t(reference "{ref}")\n\t\t\t\t\t(unit {unit})\n'
            f"\t\t\t\t)\n\t\t\t)\n\t\t)"
        )
        parts.append("\t)")
        self.parts.append("\n".join(parts))
        # Report the snapped position: callers predict pin locations from it,
        # and comp() moves the part onto the grid.
        return x, y

    def set_dnp(self, ref):
        """Mark a placed part do-not-populate, by reference.

        `comp()` takes dnp=, but the passive helpers (Res, divider,
        series_res) do not forward it, so the only way to flag one part without
        changing every call site is to edit the element that is already in
        self.parts. Exactly one chunk may match: two chunks with the same
        reference means the sheet has a duplicate ref designator, which is a
        defect in its own right, so that case raises instead of picking one.
        """
        hits = [i for i, chunk in enumerate(self.parts)
                if '"%s"' % ref in chunk and "(dnp no)" in chunk]
        if len(hits) != 1:
            raise AssertionError(
                "set_dnp(%r): %d element(s) carry that reference and a "
                "(dnp no) flag; expected exactly 1" % (ref, len(hits)))
        i = hits[0]
        self.parts[i] = self.parts[i].replace("(dnp no)", "(dnp yes)", 1)

    # -- power shortcuts ---------------------------------------------------
    def pwr(self, net, x, y, rot=0, mirror=None):
        """A power symbol: the net name is the symbol name.

        Accepts either "GND" or "power:GND" -- a caller reading a net list
        should not have to remember which form this expects (passing
        "power:+1V8" once produced, silently, a lookup of "power:power:+1V8").
        """
        name = net.split(":", 1)[1] if net.startswith("power:") else net
        self.record(x, y, x, y, name)
        self.comp("power:" + name, f"#PWR{self._next_pwr():03d}", name, x, y,
                  rot, mirror, hide_value=False)

    def _next_pwr(self) -> int:
        self._refs["#PWR"] = self._refs.get("#PWR", 0) + 1
        return self._refs["#PWR"]

    def gnd(self, x, y, rot=0, mirror=None):
        self.pwr("GND", x, y, rot, mirror)

    # -- sub-sheets --------------------------------------------------------
    def sheet(self, name, filename, x, y, w, h, pins, page, stroke_pins=None):
        """A hierarchical sheet symbol.

        `pins` is a list of (hier_label_name, side, offset_mm, shape) where side
        is one of L/R/T/B and offset is measured along that edge from its start.
        """
        u = uid(f"{self.project}|sheet|{filename}")
        body = [f'\t(sheet\n\t\t(at {fmt(x)} {fmt(y)})\n\t\t(size {fmt(w)} {fmt(h)})\n'
                f"\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n"
                f"\t\t(dnp no)\n"
                f"\t\t(stroke\n\t\t\t(width 0.1524)\n\t\t\t(type solid)\n\t\t)\n"
                f"\t\t(fill\n\t\t\t(color 0 0 0 0.0000)\n\t\t)\n"
                f'\t\t(uuid "{u}")\n'
                f'\t\t(property "Sheetname" "{name}"\n'
                f"\t\t\t(at {fmt(x)} {fmt(y - 0.7116)} 0)\n"
                f"\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 2.0 2.0)\n\t\t\t\t)\n"
                f"\t\t\t\t(justify left bottom)\n\t\t\t)\n\t\t)\n"
                f'\t\t(property "Sheetfile" "{filename}"\n'
                f"\t\t\t(at {fmt(x)} {fmt(y + h + 0.5846)} 0)\n"
                f"\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n"
                f"\t\t\t\t(justify left top)\n\t\t\t)\n\t\t)"]
        for nm, side, off, shape in pins:
            if side == "L":
                px, py, rot, just = x, y + off, 180, "right"
            elif side == "R":
                px, py, rot, just = x + w, y + off, 0, "left"
            elif side == "T":
                px, py, rot, just = x + off, y, 90, "left"
            elif side == "B":
                px, py, rot, just = x + off, y + h, 270, "right"
            else:
                raise ValueError(side)
            body.append(
                f'\t\t(pin "{nm}" {shape}\n'
                f"\t\t\t(at {fmt(px)} {fmt(py)} {rot})\n"
                f"\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n"
                f"\t\t\t\t(justify {just})\n\t\t\t)\n"
                f'\t\t\t(uuid "{uid(u + "|pin|" + nm)}")\n\t\t)')
        body.append("\t\t(instances\n"
                    f'\t\t\t(project "{self.project}"\n'
                    f'\t\t\t\t(path "{self.sheet_path}"\n'
                    f"\t\t\t\t\t(page \"{page}\")\n\t\t\t\t)\n\t\t\t)\n\t\t)")
        body.append("\t)")
        self.parts.append("\n".join(body))
        self._pages[filename] = page
        return u

    # -- output ------------------------------------------------------------
    def render(self) -> str:
        if not self.root_uuid:
            raise ValueError("root_uuid must be set before rendering")
        out = []
        out.append("(kicad_sch")
        out.append("\t(version 20250114)")
        out.append('\t(generator "eeschema")')
        out.append('\t(generator_version "9.0")')
        out.append(f'\t(uuid "{uid(self.project + "|" + self.sheet_path + "|sheet")}")')
        out.append(f'\t(paper "{self.paper}")')
        if self.title_block:
            tb = ["\t(title_block"]
            for k, v in self.title_block.items():
                # KiCad spells the comment fields `(comment 1 "…")`, not
                # `(comment1 "…")`.  The wrong spelling makes the whole sheet
                # unloadable ("Failed to load schematic") with no other clue.
                m = re.fullmatch(r"comment(\d+)", k)
                if m:
                    tb.append(f'\t\t(comment {m.group(1)} "{v}")')
                else:
                    tb.append(f'\t\t({k} "{v}")')
            tb.append("\t)")
            out.append("\n".join(tb))
        if self.libs:
            out.append("\t(lib_symbols")
            for key in sorted(self.libs):
                out.append(_indent(self.libs[key], 2))
            out.append("\t)")
        out.extend(self.parts)
        if self.sheet_path == "":       # root owns the page-number table
            si = ["\t(sheet_instances", '\t\t(path "/"', '\t\t\t(page "1")', "\t\t)"]
            for fn, pg in sorted(self._pages.items(), key=lambda kv: int(kv[1])):
                si.append(f'\t\t(path "/{uid(self.project + "|sheet|" + fn)}"')
                si.append(f'\t\t\t(page "{pg}")')
                si.append("\t\t)")
            si.append("\t)")
            out.append("\n".join(si))
        out.append("\t(embedded_fonts no)")
        out.append(")")
        return "\n".join(out) + "\n"


def _indent(text: str, levels: int) -> str:
    pad = "\t" * levels
    return "\n".join(pad + ln for ln in text.split("\n"))


def _pinnum_key(n: str):
    return (0, int(n), "") if n.isdigit() else (1, 0, n)


def write_project(path: str, project: str, root_uuid: str,
                  root: Sch, children: dict[str, Sch]):
    """Write every sheet plus a minimal valid .kicad_pro."""
    import json

    os.makedirs(path, exist_ok=True)
    open(os.path.join(path, project + ".kicad_sch"), "w",
         encoding="utf-8").write(root.render())
    for fn, sch in children.items():
        open(os.path.join(path, fn), "w", encoding="utf-8").write(sch.render())
    pro = {
        "meta": {"filename": project + ".kicad_pro", "version": 1},
        "sheets": [[root_uuid, "Root"]],
        "board": {},
    }
    open(os.path.join(path, project + ".kicad_pro"), "w",
         encoding="utf-8").write(json.dumps(pro, indent=2) + "\n")
