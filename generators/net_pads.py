"""Report the pads on named nets from the assembled KiCad netlist.

PowerShell cannot host this inline: any regex containing a character class with
a quote is parsed as .NET syntax and the command dies before python runs. Every
non-trivial query in this project is a file for that reason.
"""
import io
import re
import sys

NET = r"D:\CodeProjects\small-board\work\root.net"


def main(argv):
    want = argv or ["UART0_TX_M0", "UART0_RX_M0", "USB_OTG_ID"]
    s = io.open(NET, encoding="utf-8").read()
    # Each net block runs from its (net ...) header to the next one.
    blocks = re.split(r"\n    \(net ", s)
    found = {}
    for blk in blocks:
        m = re.match(r'\(code "[^"]*"\) \(name "([^"]*)"\)', blk)
        if not m:
            continue
        name = m.group(1)
        key = name.rsplit("/", 1)[-1]
        nodes = re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', blk)
        found.setdefault(key, []).extend(nodes)
    for w in want:
        rows = []
        for k, v in found.items():
            if k == w or k.endswith(w):
                rows.extend(v)
        if not rows:
            print("%-16s NOT PRESENT" % w)
        else:
            print("%-16s %d pad(s): %s" % (w, len(rows),
                  ", ".join("%s.%s" % r for r in sorted(rows))))


if __name__ == "__main__":
    main(sys.argv[1:])