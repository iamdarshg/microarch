"""Take GND out of the routing problem entirely.

Why
---
On this board GND is not routed: it is poured. After routing, `pour_planes.py`
fills the four GND zones, `gnd_stitch.py` adds the stitching vias and
`gnd_via_in_pad.py` stacks microvias from GND pads the pour cannot reach. That
is how every dense board with planes is built, and it is the only way GND can
work at 0.5 mm pitch: a pour needs 2 x 0.09 + 0.10 = 0.28 mm to enter a gap of
0.26 mm, so it cannot -- which is exactly why the via-in-pad step exists.

Measured with GND left in the netlist: copperline laid 188 GND segments (its
single busiest net), spent most of its search on a net that will be replaced by
copper pour, and produced 2328 of its 2641 violations as
`clearance ... between <rail> and GND` -- i.e. it routed rails up against its
own GND tracks.

Removing the net from the DSN leaves the GND pads net-less, exactly as they are
before routing. The KiCad netlist is untouched: the board file is regenerated
from the schematic, and the pour + stitching pipeline restores GND copper.

Idempotent: a DSN with no `(net GND ...)` is left alone.
"""
import os
import sys


def _balanced(text, start):
    depth = 0
    inq = False
    esc = False
    k = start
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
                return k + 1
        k += 1
    raise ValueError("unbalanced form starting at %d" % start)


def strip_net(text, name):
    """Delete the `(net <name> ...)` form from the (network ...) section."""
    start = text.find("(network")
    if start < 0:
        raise ValueError("no (network ...) section")
    j = text.find("(net " + name + "\n", start)
    if j < 0:
        j = text.find("(net " + name + " ", start)
    if j < 0:
        # already absent -- but it must not be hiding elsewhere
        assert "(net %s\n" % name not in text
        return text, False
    end = _balanced(text, j)
    out = text[:j] + text[end:]
    # swallow the newline + indent left behind
    while out[:j].endswith(" ") or out[:j].endswith("\n"):
        if out[j - 1] == "\n":
            break
        j -= 1
    return text[:j] + text[end:].lstrip("\n"), True


def main():
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, "r", encoding="utf-8") as fh:
        text = fh.read()
    before = len(text)
    text, removed = strip_net(text, "GND")
    with open(dst, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print("GND net removed from routing: %s" % ("yes" if removed else "already absent"))
    print("%d -> %d bytes" % (before, len(text)))
    # sanity: the form must be balanced and GND must really be gone from (network)
    depth = 0
    inq = False
    esc = False
    for c in text:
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
            assert depth >= 0, "paren underflow"
    assert depth == 0, "unbalanced DSN: depth %d" % depth
    net_start = text.find("(network")
    assert text.find("(net GND\n", net_start) < 0, "GND still in the network section"
    n = text[net_start:].count("\n      (net ") + text[net_start:].count("\n    (net ")
    print("parens balanced, GND absent from (network); net entries remaining ~%d" % n)


if __name__ == "__main__":
    main()