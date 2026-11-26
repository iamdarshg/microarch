"""Stop declaring the OUTER GND pours as Specctra `(plane ...)`.

Why this exists
---------------
`ExportSpecctraDSN` writes one `(plane GND (polygon <layer> ...))` entry for
every zone on the board. This board has four GND zones: F.Cu, B.Cu, In2.Cu and
In5.Cu.

In Specctra a `(plane ...)` declaration means **the whole layer is filled with
that net's copper**. That is true for In2/In5 (solid return planes) but it is
FALSE for F.Cu/B.Cu, which carry a *pour* -- copper everywhere a clearance band
around the other nets allows.

Measured consequence: copperline routed 375 segments and then reported exit 5
with dozens of

    "clearance -0.150000mm below 0.090000mm between VCC3V3_SYS and GND" layer 0

i.e. every track it laid on F.Cu was "inside" the GND plane polygon it had been
told covers the layer. It was not a margin error -- 0.150 mm short is exactly
the error you get when the other object is on top of you.

The fix is the normal KiCad workflow: route on bare outer layers, then re-fill
the pours afterwards. The inner planes stay declared, because they are real and
must not be cut (the `wire_keepout`s from add_plane_keepouts already protect
them).

Idempotent: a DSN with no outer plane entries is left untouched.
"""
import os
import re
import sys

OUTER = ("F.Cu", "B.Cu")


def drop_outer_planes(text):
    """Delete `(plane NET (polygon F.Cu ...))` and B.Cu. Returns (text, dropped)."""
    dropped = []
    out = []
    i = 0
    while True:
        j = text.find("(plane ", i)
        if j < 0:
            out.append(text[i:])
            break
        # balanced walk to the end of this (plane ...) form
        k = j
        depth = 0
        inq = False
        esc = False
        while k < len(text):
            c = text[k]
            if inq:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    inq = False
            elif c == '"':
                inq = True
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    k += 1
                    break
            k += 1
        form = text[j:k]
        m = re.search(r"\(polygon\s+(F\.Cu|B\.Cu)\b", form)
        if m:
            dropped.append(m.group(1))
            out.append(text[i:j])
            # swallow the following newline+indent so no blank line is left
            nl = text.find("\n", k)
            i = (nl + 1) if 0 <= nl <= k + 2 else k
        else:
            out.append(text[i:k])
            i = k
    return "".join(out), dropped


def main():
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, "r", encoding="utf-8", errors="strict") as fh:
        text = fh.read()
    before = len(text)
    text, dropped = drop_outer_planes(text)
    with open(dst, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print("outer planes dropped: %s" % (", ".join(dropped) if dropped else "none"))
    print("%d -> %d bytes" % (before, len(text)))
    # the inner planes must survive
    for layer in ("In2.Cu", "In5.Cu"):
        assert "(plane GND (polygon %s" % layer in text, (
            "inner plane %s disappeared" % layer)
    for layer in OUTER:
        assert "(plane GND (polygon %s" % layer not in text, (
            "outer plane %s survived" % layer)
    print("inner planes intact, no outer planes declared")


if __name__ == "__main__":
    main()
