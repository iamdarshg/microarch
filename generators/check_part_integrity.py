"""Verify symbol<->footprint integrity across the whole project part set.

The link that matters is the symbol's `Footprint` property, not the library
name: `ddr:MT41K512M16VRP` points at `MT41K512M16:FBGA-96_...`, and `small-board`
parts point at their own `.pretty` dirs. Checking by library name gives false
mismatches.

Two failure modes this catches, both of which silently break a real board:
  * a footprint pad with no symbol pin  -> pad is unconnected, DRC "unrouted"
  * a symbol pin with no footprint pad  -> symbol pin maps to nothing, silently
    absent from the netlist's copper
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "kicad", "parts")


def footprint_pads(fp_lib: str, fp_name: str):
    d = os.path.join(P, fp_lib + ".pretty")
    if not os.path.isdir(d):
        return None, f"missing dir {fp_lib}.pretty"
    f = os.path.join(d, fp_name + ".kicad_mod")
    if not os.path.exists(f):
        cands = [x for x in os.listdir(d) if x.endswith(".kicad_mod")]
        if len(cands) == 1:
            f = os.path.join(d, cands[0])
            fp_name = cands[0][:-10]
        else:
            return None, f"no {fp_name}.kicad_mod among {cands}"
    t = open(f, encoding="utf-8").read()
    pads = re.findall(r'\(pad "?([^"\s()]+)"?\s+\w+\s+', t)
    return set(pads), None


def symbol_props(blk: str):
    out = {}
    for m in re.finditer(r'\(property\s+"([^"]+)"\s+"([^"]*)"', blk):
        out[m.group(1)] = m.group(2)
    return out


def main():
    K.LOCAL_LIBS.clear()
    for f in sorted(os.listdir(P)):
        if f.endswith(".kicad_sym"):
            K.LOCAL_LIBS[f[:-10]] = os.path.join(P, f)

    bad = 0
    print(f"{'library':16s} {'symbol':26s} {'pins':>5s} {'pads':>5s} "
          f"{'nopad':>6s} {'nopin':>6s}  status")
    for lib in sorted(K.LOCAL_LIBS):
        for name in K.lib_blocks(lib):
            blk = K.lib_blocks(lib)[name]
            pins = K.pin_geometry(lib, name)
            props = symbol_props(blk)
            fp = props.get("Footprint", "")
            if not fp or ":" not in fp:
                status = "no footprint property"
                pads = set()
            else:
                fp_lib, fp_name = fp.split(":", 1)
                pads, err = footprint_pads(fp_lib, fp_name)
                if pads is None:
                    status = err
                    pads = set()
                else:
                    status = "OK"
            nopad = sorted(set(pins) - pads)
            nopin = sorted(pads - set(pins))
            if nopad or nopin:
                bad += 1
                status = f"MISMATCH nopad={nopad[:4]} nopin={nopin[:4]}"
            print(f"{lib:16s} {name:26s} {len(pins):5d} {len(pads):5d} "
                  f"{len(nopad):6d} {len(nopin):6d}  {status}")
    print(f"\n{bad} part(s) with pin/pad mismatch")


if __name__ == "__main__":
    main()