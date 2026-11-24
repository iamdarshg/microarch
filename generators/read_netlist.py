"""Read a KiCad s-expression netlist and report nets, per the line-wise rules."""
import os
import re
import sys


def load(path):
    nets = {}
    cur = None
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    for line in text.splitlines():
        m = re.search(r'\(net \(code "[^"]*"\) \(name "([^"]*)"\)', line)
        if m:
            cur = m.group(1)
            nets.setdefault(cur, [])
            continue
        m = re.search(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', line)
        if m and cur:
            nets[cur].append((m.group(1), m.group(2)))
    return nets


if __name__ == "__main__":
    nets = load(sys.argv[1])
    want = sys.argv[2:] or []
    print(len(nets), "nets,", sum(len(v) for v in nets.values()), "nodes")
    for k in want:
        v = nets.get(k, [])
        refs = sorted(set(r for r, p in v))
        print(f"{k}: {len(v)} nodes, {len(refs)} parts: {refs[:14]}")
