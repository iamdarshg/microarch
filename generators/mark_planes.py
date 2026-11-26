"""Mark the two ground layers as Specctra *plane* layers.

Why this exists
---------------
Copperline decides which layers it may route on from the layer's declared type:
``Layer.layer_type`` is "signal" (routable) or "plane" (reference copper) --
see ``board.h`` L34.

Neither of our two input paths can say "plane" as things stand:

* ``src/kicad.cpp::parse_layers`` never sets ``layer_type`` at all, so every
  copper layer of a .kicad_pcb arrives as "signal" no matter what the file's
  ``(layers ...)`` block says.  Measured consequence: a run on
  ``work/cl_board.kicad_pcb`` cut **147 segments into In2.Cu and In5.Cu**, i.e.
  it sliced the return planes that the whole 8-layer stack exists to provide.
* ``ExportSpecctraDSN`` writes ``(type signal)`` for all eight copper layers,
  including In2.Cu / In5.Cu, even though the zones on them are poured.

But ``src/dsn.cpp:130`` *does* honour ``(type plane)``:

    layer.layer_type = (type == "plane") ? "plane" : "signal";

and ``rules.cpp`` L349/384/400 skip every non-"signal" layer when it computes
trace-width and clearance rules, so a plane layer is excluded from routing by
the same token.  So the DSN is the one input path where the plane-ness can be
expressed, and this script rewrites those two layer headers.

Usage
-----
    python -X utf8 generators/mark_planes.py work/cl.dsn work/cl_plane.dsn

Idempotent: a DSN whose layers are already planes is reported, not rewritten.
"""
from __future__ import annotations

import re
import sys

# Layers that carry a poured reference plane and must not be routed on.
PLANE_LAYERS = ("In2.Cu", "In5.Cu")


def mark(text: str) -> tuple[str, list[str]]:
    """Return (rewritten text, list of layer names actually changed)."""
    changed: list[str] = []
    for name in PLANE_LAYERS:
        # Each DSN layer block starts "(layer <name>" and carries its type in the
        # first child list.  Anchor on the layer name, then take the FIRST
        # "(type ...)" that follows it, so we never touch a different layer.
        head = re.compile(r"\(layer\s+" + re.escape(name) + r"\b")
        m = head.search(text)
        if not m:
            raise SystemExit(f"mark_planes: layer {name} not found in the DSN")
        t = re.compile(r"\(type\s+(\w+)\s*\)")
        tm = t.search(text, m.end())
        if not tm:
            raise SystemExit(f"mark_planes: no (type ...) after layer {name}")
        # Guard: the type we found must belong to this layer and not to the next
        # one.  If another "(layer " appears between them the match is wrong.
        between = text[m.end():tm.start()]
        if "(layer" in between:
            raise SystemExit(
                f"mark_planes: found the type of the NEXT layer while editing {name}"
            )
        if tm.group(1) == "plane":
            continue
        if tm.group(1) != "signal":
            raise SystemExit(
                f"mark_planes: layer {name} has unexpected type {tm.group(1)!r}"
            )
        text = text[: tm.start()] + "(type plane)" + text[tm.end():]
        changed.append(name)
    return text, changed


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    src, dst = argv[1], argv[2]
    with open(src, "r", encoding="utf-8", errors="surrogateescape") as fh:
        text = fh.read()
    out, changed = mark(text)
    with open(dst, "w", encoding="utf-8", errors="surrogateescape") as fh:
        fh.write(out)
    if changed:
        print(f"marked as plane: {', '.join(changed)}  -> {dst}")
    else:
        print(f"already planes (nothing to do): {', '.join(PLANE_LAYERS)}  -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
