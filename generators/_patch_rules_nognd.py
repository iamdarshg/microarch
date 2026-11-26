"""Produce a rules config with GND removed, for the GND-stripped routing DSN.

Copperline validates the config against the board and refuses the whole run on
one unknown name (`{"code":"malformed_rules","message":"config nets: unknown net
'GND'"}`). That is correct behaviour -- a typed net name that matches nothing is
almost always a typo -- but here GND is deliberately absent from the routing
problem, so it must be absent from the config too.

Everything else is copied through unchanged: this only deletes the `GND` entry.
Idempotent.
"""
import json
import sys


def main():
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)
    nets = cfg.get("nets", {})
    had = "GND" in nets
    nets.pop("GND", None)
    with open(dst, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(cfg, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print("GND entry removed from config: %s" % ("yes" if had else "already absent"))
    print("nets remaining: %d" % len(nets))


if __name__ == "__main__":
    main()