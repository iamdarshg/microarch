"""Parse a kicadsexpr netlist into (netname -> [(ref, pin), ...]) and report."""
import re
import sys
import collections


def parse(path):
    text = open(path, encoding="utf-8").read()
    start = text.index("(nets")
    body = text[start:]
    nets = collections.OrderedDict()
    # split on net headers; each block runs to the next header or the end
    parts = re.split(r'\(net \(code "\d+"\) \(name "([^"]*)"\)', body)
    # parts[0] is junk, then name, block, name, block, ...
    for i in range(1, len(parts) - 1, 2):
        name = parts[i]
        block = parts[i + 1]
        nodes = re.findall(r'\(node \(ref "([^"]*)"\) \(pin "([^"]*)"\)', block)
        nets[name] = nodes
    return nets


if __name__ == "__main__":
    path = sys.argv[1]
    nets = parse(path)
    print("%s: %d nets" % (path, len(nets)))
    want = sys.argv[2:] or None
    for name, nodes in nets.items():
        base = name.rsplit("/", 1)[-1]
        if want and not any(w in name for w in want):
            continue
        print("  %-24s %d: %s" % (
            base, len(nodes), " ".join("%s.%s" % n for n in nodes)))
    singles = [(n, v) for n, v in nets.items() if len(v) == 1]
    print("\nSINGLE-NODE NETS (%d):" % len(singles))
    for n, v in singles:
        print("  %-26s %s.%s" % (n, v[0][0], v[0][1]))