"""Print the members of one net from a KiCad sexpr netlist.

WHY NOT GREP

The netlist is a nested s-expression: a `(net ...)` block contains a variable
number of `(node ...)` lines and nothing delimits it except the closing paren,
so `Select-String -Context` returns a fixed number of lines and either truncates a
big net or spills into the next one. This walks the block by paren depth.

Usage:
    python -X utf8 generators/net_members.py <netlist> <net-name> [<net-name> ...]
"""
import io
import re
import sys

NODE_RE = re.compile(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)')


def blocks(text):
    """Yield (net_name, body) for every top-level (net ...) in the netlist."""
    for m in re.finditer(r'\(net \(code "[^"]*"\) \(name "([^"]*)"\)', text):
        start = m.end()
        depth = 1
        i = start
        while i < len(text) and depth:
            if text[i] == "(":
                depth += 1
            elif text[i] == ")":
                depth -= 1
            i += 1
        yield m.group(1), text[start:i - 1]


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    with io.open(argv[0], encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    want = set(argv[1:])
    seen = set()
    for name, body in blocks(text):
        leaf = name.rsplit("/", 1)[-1]
        if name in want or leaf in want:
            nodes = NODE_RE.findall(body)
            print("%s  (%d nodes)" % (name, len(nodes)))
            for ref, pin in nodes:
                print("    %-8s pin %s" % (ref, pin))
            seen.add(name)
            seen.add(leaf)
    missing = want - seen
    if missing:
        print("\nNOT FOUND: %s" % ", ".join(sorted(missing)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))