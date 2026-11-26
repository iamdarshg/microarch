"""Rewrite a KiCad-exported Specctra DSN into the dialect copperline accepts.

Why this exists
---------------
Copperline's DSN importer (`src/dsn.cpp`) understands a narrower DSN than
`pcbnew.ExportSpecctraDSN` emits.  Three concrete mismatches were measured on
`work/cl.dsn` (372,470 B, from KiCad 9.0.7):

1. **`(string_quote ")` breaks the lexer.**  KiCad writes

       (parser
         (string_quote ")
         (space_in_quoted_tokens on)
         ...)

   The lexer (`src/sexpr.cpp::parse_quoted`) treats every `"` as a string
   delimiter and has no notion of a user-declared quote character, so that
   line opens an unterminated string.  Result: every DSN input fails with
   `bad DSN: unterminated string in s-expr` (exit 2) -- measured on both
   `cl.dsn` and `cl_plane.dsn`, i.e. the plane marking was never even reached.
   The token is therefore dropped; KiCad never uses `"` inside a token, so
   nothing is lost.

2. **The boundary is `(path pcb 0 ...)`, which is not parsed.**  copperline
   accepts `(boundary (rect ...))` or `(boundary (polygon ...))`; anything else
   leaves `width_nm == 0` and it raises
   `DSN: missing (structure (boundary ...)) extents`.  KiCad writes a rounded
   rectangle as an arc-faceted path, whose coordinates are already a plain
   point list, so `path pcb 0` -> `polygon` is a pure relabelling.

3. **Plane layers are declared `signal`.**  `src/dsn.cpp:130` reads
   `(type plane)` and `rules.cpp` L349/384/400 skip non-signal layers, so a
   layer marked `plane` is excluded from routing.  The stackup's two solid GND
   layers must be marked, or the router cuts traces into the return planes
   (measured: 147 segments on In2.Cu/In5.Cu in a kicad_pcb run).

Ordering matters: strip the quote token FIRST, because until it is gone the
file cannot be lexed at all, so neither of the other edits can be verified.

Usage
-----
    python -X utf8 generators/dsn_for_copperline.py work/cl.dsn work/cl_cl.dsn

Idempotent.  Raises with the specific reason if any anchor is missing, so a
KiCad export change surfaces as an error instead of a silently useless file.
"""
from __future__ import annotations

import re
import sys

PLANE_LAYERS = ("In2.Cu", "In5.Cu")


def strip_string_quote(text: str) -> tuple[str, bool]:
    """Remove `(string_quote ")` -- it unbalances the lexer's quote handling."""
    token = '(string_quote ")'
    if token not in text:
        return text, False
    if text.count(token) != 1:
        raise SystemExit(
            f"dsn_for_copperline: expected exactly one {token!r}, "
            f"found {text.count(token)}"
        )
    return text.replace(token, "", 1), True


def _balanced(text: str, start: int) -> int:
    """Return the index just past the form that opens at `start`."""
    depth = 0
    i = start
    in_quote = False
    while i < len(text):
        c = text[i]
        if in_quote:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                in_quote = False
        elif c == '"':
            in_quote = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise SystemExit("dsn_for_copperline: unbalanced form")


def _first_token(text: str) -> str:
    """Read the first token of a form body, preserving any surrounding quotes."""
    i = 0
    while i < len(text) and text[i] in " \t\r\n":
        i += 1
    if i < len(text) and text[i] == '"':
        j = i + 1
        while j < len(text):
            if text[j] == "\\":
                j += 2
                continue
            if text[j] == '"':
                return text[i : j + 1]
            j += 1
        raise SystemExit("dsn_for_copperline: unterminated quoted token")
    j = i
    while j < len(text) and text[j] not in " \t\r\n()":
        j += 1
    return text[i:j]


def swap_component_place(text: str) -> tuple[str, int]:
    """Rewrite `(component IMAGE (place REF x y ...))` as `(component REF (place IMAGE x y ...))`.

    This is NOT a stylistic choice: copperline's DSN importer at `src/dsn.cpp`
    reads the two operands the other way round from the Specctra standard.

        std::string ref  = atom_str(comp, 1, "");          // takes the IMAGE id
        p.part           = atom_str(plc,  1, "");          // takes the REF

    Every real KiCad DSN therefore fails with
        `DSN: pin 'U1102-3' names an unplaced component`
    because it records the reference as an *image* name and can never find the
    pad lookup.  Writing the operands swapped makes an unmodified KiCad export
    load correctly, without patching the router's source.  One component block
    may carry several `(place ...)` entries sharing an image, so the block is
    expanded into one component per placement.
    """
    out: list[str] = []
    pos = 0
    swaps = 0
    while True:
        m = re.compile(r"\(component\s").search(text, pos)
        if not m:
            out.append(text[pos:])
            break
        out.append(text[pos : m.start()])
        end = _balanced(text, m.start())
        block = text[m.start() : end]

        # Image id = the first token after the keyword.
        body = block[len("(component") :]
        image_tok = _first_token(body)
        if not image_tok:
            raise SystemExit("dsn_for_copperline: (component) with no image id")

        # Collect every (place ...) leaf in this block.
        places: list[str] = []
        p = 0
        while True:
            pm = re.compile(r"\(place\s").search(block, p)
            if not pm:
                break
            pe = _balanced(block, pm.start())
            places.append(block[pm.start() : pe])
            p = pe
        if not places:
            raise SystemExit(f"dsn_for_copperline: (component {image_tok}) has no place")

        for pl in places:
            # pl is the whole form "(place REF x y side rot (PN part))" -- outer
            # parens included.  Strip them first; wrapping them again double-counts
            # the closing paren and corrupts the file's balance (measured:
            # "unexpected ')' in s-expr" at the first component).
            inner = pl[1:-1].lstrip()
            if not inner.startswith("place"):
                raise SystemExit(f"dsn_for_copperline: unexpected place form {pl[:40]!r}")
            inner = inner[len("place") :].lstrip()
            ref_tok = _first_token(inner)
            if not ref_tok:
                raise SystemExit("dsn_for_copperline: (place) with no reference")
            remainder = inner[len(ref_tok) :]  # coords, side, rot, (PN ...)
            out.append(f"(component {ref_tok}\n      (place {image_tok}{remainder})\n    )")
            swaps += 1
        pos = end
    return "".join(out), swaps


def _split_head(inner: str) -> list[tuple[str, str]]:
    """Split a form body into ("atom"|"form", text) pieces, left to right.

    Needed because an image pin's body can be any of

        Padstack 1 -840 1350                      (most pads)
        Padstack (rotate 90) 12 -4500 -5890       (rotated pads)

    A plain ``.split()`` sees five fields in the second case and cannot tell an
    atom from a nested form, which is exactly how the first version of this
    converter failed: ``image pin has 5 fields after the padstack name``.
    """
    out: list[tuple[str, str]] = []
    i = 0
    n = len(inner)
    while i < n:
        c = inner[i]
        if c in " \t\r\n":
            i += 1
            continue
        if c == "(":
            end = _balanced(inner, i)
            out.append(("form", inner[i:end]))
            i = end
            continue
        if c == '"':
            j = i + 1
            while j < n:
                if inner[j] == "\\":
                    j += 2
                    continue
                if inner[j] == '"':
                    break
                j += 1
            out.append(("atom", inner[i : j + 1]))
            i = j + 1
            continue
        j = i
        while j < n and inner[j] not in " \t\r\n()":
            j += 1
        out.append(("atom", inner[i:j]))
        i = j
    return out


def strip_padstack_from_image_pins(text: str) -> tuple[str, int]:
    """Rewrite `(pin PADSTACK [modifiers] PADNUM x y)` -> `(pin PADNUM x y)`.

    copperline's DSN importer reads an image pin positionally (`src/dsn.cpp`):

        std::string pad = atom_str(pin, 1, "");     // expects the pad NUMBER
        double x        = u2mm(atom_num(pin, 2));   // expects x
        double y        = u2mm(atom_num(pin, 3));   // expects y

    but KiCad writes the Specctra form with the padstack NAME first, sometimes
    followed by a nested ``(rotate N)`` modifier:

        (pin Rect[T]Pad_725x522_um 1 -840 1350)
        (pin Rect[T]Pad_1500x600_um (rotate 90) 12 -4500 -5890)

    So copperline keys its pad map by padstack name and reads the pad number as
    a coordinate.  Every real board then dies with
    ``DSN: image '...' has no pin '3'``.  Dropping the padstack name and any
    nested modifiers leaves exactly the three fields it expects.

    The rotation is dropped rather than preserved because the importer has no
    field for it: it stores only ``images[part][pad] = {x, y}``.  Pad rotation
    affects copper shape, not connectivity, and this board's rotated pads are
    all far from the 0.5 mm-pitch fields where shape matters.

    Only image-block pins are touched; the ``(pins ...)`` list under
    ``(network (net ...))`` is bare ``REF-PAD`` atoms and is left alone.
    """
    out: list[str] = []
    pos = 0
    count = 0
    while True:
        m = re.compile(r"\(image\s").search(text, pos)
        if not m:
            out.append(text[pos:])
            break
        out.append(text[pos : m.start()])
        end = _balanced(text, m.start())
        block = text[m.start() : end]

        rebuilt: list[str] = []
        p = 0
        while True:
            pm = re.compile(r"\(pin\s").search(block, p)
            if not pm:
                rebuilt.append(block[p:])
                break
            rebuilt.append(block[p : pm.start()])
            pe = _balanced(block, pm.start())
            form = block[pm.start() : pe]
            pieces = _split_head(form[1:-1].lstrip()[len("pin") :])
            # pieces[0] is the padstack name; drop it and every nested modifier.
            tail = [t for kind, t in pieces[1:] if kind == "atom"]
            if len(tail) != 3:
                raise SystemExit(
                    "dsn_for_copperline: image pin left %d atom fields after "
                    "dropping the padstack name, expected 3 (pad x y): %r"
                    % (len(tail), form[:90])
                )
            rebuilt.append("(pin " + " ".join(tail) + ")")
            count += 1
            p = pe
        out.append("".join(rebuilt))
        pos = end
    return "".join(out), count


def add_plane_keepouts(text: str) -> tuple[str, int]:
    """Forbid track routing on the plane layers with a full-board `wire_keepout`.

    Marking a layer `(type plane)` does NOT stop copperline routing on it -- it
    only excludes the layer from *impedance* solves (`rules.cpp` L349/384/400
    are all inside `ImpedanceSystem`).  Measured: a kicad_pcb run with the
    planes poured still laid 147 segments on In2.Cu/In5.Cu.

    Keepouts, by contrast, are real obstacles: `src/dsn.cpp` parses
    `wire_keepout`/`via_keepout` with an optional `(layer ...)` child and
    inserts them into the escape/route spatial index as `CopperKind::kKeepout`
    carrying that layer (`escape.cpp` L960).  A keepout covering the whole plane
    layer therefore makes the layer unroutable while leaving vias free to pass
    through and land on the plane -- exactly the constraint a poured ground
    layer imposes.

    Only `wire_keepout` is added, deliberately: a `via_keepout` would block the
    GND vias that tie the planes to the pads.

    Extents are taken from the boundary polygon this script already produced,
    so no separate board-size argument can drift out of sync with the file.
    """
    pg = re.search(r"\(boundary\s*\n?\s*\(polygon\b([^)]*)\)", text)
    if not pg:
        raise SystemExit("dsn_for_copperline: no (boundary (polygon ...)) to size keepouts")
    nums = [float(v) for v in pg.group(1).split()]
    if len(nums) < 4 or len(nums) % 2:
        raise SystemExit("dsn_for_copperline: boundary polygon has bad coordinate count")
    xs, ys = nums[0::2], nums[1::2]
    x1, x2 = int(min(xs)), int(max(xs))
    y1, y2 = int(min(ys)), int(max(ys))

    m = re.search(r"\(structure\s", text)
    if not m:
        raise SystemExit("dsn_for_copperline: no (structure ...) block")
    close = _balanced(text, m.start()) - 1  # index of structure's closing ")"

    blocks = []
    for name in PLANE_LAYERS:
        blocks.append(
            "    (wire_keepout\n"
            f"      (rect {x1} {y1} {x2} {y2})\n"
            f"      (layer {name})\n"
            "    )"
        )
    out = text[:close] + "\n".join(blocks) + "\n  " + text[close:]
    return out, len(blocks)


def boundary_path_to_polygon(text: str) -> tuple[str, bool]:
    """Rewrite `(boundary (path pcb 0 x y ...))` as `(boundary (polygon x y ...))`."""
    m = re.search(r"\(boundary\s*\n?\s*\(path\s+pcb\s+0\b", text)
    if not m:
        if re.search(r"\(boundary\s*\n?\s*\(polygon\b", text):
            return text, False  # already converted
        raise SystemExit("dsn_for_copperline: no (boundary (path pcb 0 ...)) found")

    # Walk forward from the "(path pcb 0" head, tracking paren depth, to find the
    # balanced extent of the path form.  A regex cannot do this reliably.
    start = text.rindex("(", m.start(), m.end())
    depth = 0
    i = start
    while i < len(text):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                break
        i += 1
    if depth != 0:
        raise SystemExit("dsn_for_copperline: unbalanced (path ...) form")
    inner = text[start + 1 : i]  # "path pcb 0  41195.1 -19.215 ..."
    parts = inner.split()
    if parts[:3] != ["path", "pcb", "0"]:
        raise SystemExit(f"dsn_for_copperline: unexpected path head {parts[:3]!r}")
    body = " ".join(parts[3:])
    n = len(parts) - 3
    if n % 2:
        raise SystemExit(f"dsn_for_copperline: odd coordinate count ({n}) in boundary path")
    new = "(polygon " + body + ")"
    return text[:start] + new + text[i + 1 :], True


def mark_planes(text: str) -> tuple[str, list[str]]:
    """Mark PLANE_LAYERS as `(type plane)` so the router keeps off them.

    Returns (rewritten text, layer names changed).  The text MUST be returned --
    an earlier version returned only the list and the caller discarded the edit,
    so the file was written with `(type signal)` after reporting "marked".
    """
    changed: list[str] = []
    for name in PLANE_LAYERS:
        head = re.compile(r"\(layer\s+" + re.escape(name) + r"\b")
        m = head.search(text)
        if not m:
            raise SystemExit(f"dsn_for_copperline: layer {name} not found")
        t = re.compile(r"\(type\s+(\w+)\s*\)")
        tm = t.search(text, m.end())
        if not tm:
            raise SystemExit(f"dsn_for_copperline: no (type ...) after layer {name}")
        if "(layer" in text[m.end() : tm.start()]:
            raise SystemExit(
                f"dsn_for_copperline: found the NEXT layer's type while editing {name}"
            )
        if tm.group(1) == "plane":
            continue
        if tm.group(1) != "signal":
            raise SystemExit(
                f"dsn_for_copperline: layer {name} has unexpected type {tm.group(1)!r}"
            )
        text = text[: tm.start()] + "(type plane)" + text[tm.end() :]
        changed.append(name)
    return text, changed


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    src, dst = argv[1], argv[2]
    with open(src, encoding="utf-8", errors="surrogateescape") as fh:
        text = fh.read()
    before = len(text)

    text, did_quote = strip_string_quote(text)
    text, did_boundary = boundary_path_to_polygon(text)
    text, changed = mark_planes(text)
    text, swaps = swap_component_place(text)
    text, padpins = strip_padstack_from_image_pins(text)
    text, kos = add_plane_keepouts(text)

    with open(dst, "w", encoding="utf-8", errors="surrogateescape") as fh:
        fh.write(text)

    print(f"string_quote stripped: {'yes' if did_quote else 'already absent'}")
    print(f"boundary path->polygon: {'yes' if did_boundary else 'already polygon'}")
    print(f"plane layers marked: {', '.join(changed) if changed else 'already plane'}")
    print(f"component/place operands swapped: {swaps}")
    print(f"image pins normalised to (pin N x y): {padpins}")
    print(f"plane wire_keepouts added: {kos}")
    print(f"{before} -> {len(text)} bytes   {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))