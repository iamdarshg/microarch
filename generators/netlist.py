"""Parse a KiCad netlist into the flat data a PCB builder needs.

Written because two earlier attempts guessed at the netlist layout and silently
returned ZERO components: a regex anchored on `\\n    )` cannot match a block
whose children have their own indentation, and `(footprint "...")` sits directly
on the comp line while a *field* of the same name also exists inside `(fields)`.
Both failures printed "comps 0" rather than raising, so every consumer saw an
empty board and had nothing to complain about.

The only reliable way to read this format is a paren walk: find `(comp (ref`, then
consume to the matching close paren, tracking nesting.
"""


def blocks(text, keyword):
    """Yield the balanced-paren text of every `(keyword ...)` block."""
    needle = "(" + keyword
    i = 0
    n = len(text)
    while True:
        j = text.find(needle, i)
        if j < 0:
            return
        # The keyword must be followed by a delimiter, else `(comp` matches
        # `(components` and the walk starts inside the wrong construct.
        after = text[j + len(needle):j + len(needle) + 1]
        if after not in (" ", ")", "\n", "\t", "("):
            i = j + 1
            continue
        depth = 0
        k = j
        while k < n:
            ch = text[k]
            if ch == '"':
                # Skip strings so a paren inside a value cannot desync the walk.
                k += 1
                while k < n and text[k] != '"':
                    if text[k] == "\\":
                        k += 1
                    k += 1
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    yield text[j:k + 1]
                    break
            k += 1
        i = k + 1


def _one(pat, s, default="", group=1):
    import re
    m = re.search(pat, s)
    return m.group(group) if m else default


def parse(path):
    """-> (comps, nets).

    comps: {ref: {"value", "footprint", "lib", "part"}}
    nets:  {net_name: [(ref, pin), ...]}
    """
    with open(path, encoding="utf-8") as fh:
        text = fh.read()

    comps = {}
    for blk in blocks(text, "comp"):
        ref = _one(r'\(ref "([^"]+)"\)', blk)
        if not ref:
            continue
        comps[ref] = {
            "value": _one(r'\(value "([^"]*)"\)', blk),
            # The FIRST `(footprint "…")` on the comp line is the assignment;
            # the one inside `(fields ...)` repeats it and would be harmless to
            # read too, but taking the first keeps the two sources consistent.
            "footprint": _one(r'\(footprint "([^"]*)"\)', blk),
            "lib": _one(r'\(libsource \(lib "([^"]*)"\)', blk),
            "part": _one(r'\(libsource \(lib "[^"]*"\) \(part "([^"]*)"\)', blk),
        }

    nets = {}
    for blk in blocks(text, "net"):
        name = _one(r'\(name "([^"]*)"\)', blk)
        if not name:
            continue
        nodes = []
        for nb in blocks(blk, "node"):
            r = _one(r'\(ref "([^"]+)"\)', nb)
            p = _one(r'\(pin "([^"]+)"\)', nb)
            if r and p:
                nodes.append((r, p))
        if name in nets:
            # Same net name twice means two unconnected fragments that share a
            # spelling -- exactly the defect fix_cross_sheet_labels exists for.
            raise AssertionError(
                "net %r appears twice; that is two fragments, not one net" % name)
        nets[name] = nodes

    return comps, nets


def report(path):
    comps, nets = parse(path)
    print("components %d, nets %d" % (len(comps), len(nets)))
    no_fp = sorted(r for r, c in comps.items() if not c["footprint"])
    print("without footprint: %d" % len(no_fp))
    for r in no_fp[:40]:
        print("   ", r, comps[r]["value"])
    single = [n for n, v in nets.items() if len(v) < 2]
    print("single-node nets: %d" % len(single))
    for n in single[:20]:
        print("   ", n, nets[n])
    return comps, nets


if __name__ == "__main__":
    import sys
    report(sys.argv[1])
