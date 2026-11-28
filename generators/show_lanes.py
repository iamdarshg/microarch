"""Print the DSI and CSI lane nets with their nodes, from the project netlist.

Written as a file because PowerShell mangles inline python containing regex
quotes (documented trap in this project: heredocs and `python -c` both fail).

Run under KiCad python or system python; this needs no pcbnew.
    python -X utf8 generators\show_lanes.py work\root.net
"""
import re
import sys

NET_RE = re.compile(r'\(net \(code "[^"]*"\) \(name "([^"]*)"\)')
NODE_RE = re.compile(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)')

WANT = ("DSI_", "CSI_", "CAM_")


def load(path):
    nets = {}
    cur = None
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    for ln in text.splitlines():
        m = NET_RE.search(ln)
        if m:
            cur = m.group(1)
            nets[cur] = []
            continue
        m = NODE_RE.search(ln)
        if m and cur:
            nets[cur].append((m.group(1), m.group(2)))
    return nets


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else r"work\root.net"
    nets = load(path)
    lanes = {k: v for k, v in nets.items() if any(w in k for w in WANT)}
    width = max(len(k) for k in lanes) if lanes else 10
    for k in sorted(lanes):
        print(f"{k:<{width}}  {lanes[k]}")

    print()
    # A differential lane is complete only when exactly the connector pad and the
    # SoC ball are on it.  One node means the pair exists on one side only.
    diff = [k for k in lanes if re.search(r"_(D[0-3]|CLK)[PN]$", k)]
    bad = [k for k in diff if len(lanes[k]) != 2]
    print(f"differential lane nets: {len(diff)}")
    print(f"lanes that are NOT a clean 2-node pad+ball pair: {len(bad)}")
    for k in bad:
        print(f"  {k}: {lanes[k]}")


if __name__ == "__main__":
    main()
