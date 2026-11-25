"""Find the pcbnew call order that actually produces a F.Cu->In1.Cu microvia.

The bug: `SetLayerPair(F.Cu, In1.Cu)` followed by `SetViaType(VIATYPE_MICROVIA)`
produced `(layers "F.Cu" "B.Cu")` on every one of 423 vias -- a full-stack
"microvia", which is not a legal object and which DRC then judges against the
through-via rules (it reported annular 0.05 < 0.10 and diameter 0.20 < 0.30).

This tries the plausible orders on a throwaway board and prints what the saved
sexpr actually says, because asking pcbnew for the layer pair through a getter
crashes in this build: `PCB_VIA::GetWidth called without a layer argument`.
"""
import io
import os
import re
import tempfile

import pcbnew

MM = 1000000.0
TMP = tempfile.mkdtemp(prefix="viatest_")


def try_order(name, order, allow_micro):
    b = pcbnew.BOARD()
    ds = b.GetDesignSettings()
    if allow_micro:
        for attr, val in (("m_MicroViasAllowed", True),
                          ("m_MicroViasMinDrill", int(0.05 * MM)),
                          ("m_MicroViasMinSize", int(0.10 * MM))):
            if hasattr(ds, attr):
                setattr(ds, attr, val)
    b.SetEnabledLayers(pcbnew.LSET.AllLayersMask())

    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(int(10 * MM), int(10 * MM)))
    for step in order:
        try:
            if step == "size":
                v.SetWidth(int(0.20 * MM))
            elif step == "drill":
                v.SetDrill(int(0.10 * MM))
            elif step == "type_first_micro":
                v.SetViaType(pcbnew.VIATYPE_MICROVIA)
            elif step == "pair":
                v.SetLayerPair(b.GetLayerID("F.Cu"), b.GetLayerID("In1.Cu"))
            elif step == "pair_first":
                v.SetLayerPair(b.GetLayerID("F.Cu"), b.GetLayerID("B.Cu"))
            elif step == "type_through":
                v.SetViaType(pcbnew.VIATYPE_THROUGH)
        except Exception as exc:
            print("  %-34s step %-18s raised %s" % (name, step, exc))
            return None
    b.Add(v)

    p = os.path.join(TMP, re.sub(r"\W+", "_", name) + ".kicad_pcb")
    b.Save(p)
    with io.open(p, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    m = re.search(r"\(via\s+(\w+).*?\(layers\s+\"([^\"]+)\"\s+\"([^\"]+)\"\)",
                  text, re.S)
    if not m:
        print("  %-34s NO VIA IN FILE" % name)
        return None
    print("  %-34s -> kind=%-5s %s -> %s" % (name, m.group(1), m.group(2),
                                             m.group(3)))
    return (m.group(1), m.group(2), m.group(3))


def main():
    print("testing call orders (want: micro, F.Cu -> In1.Cu)")
    orders = [
        ("size,drill,pair,type_micro", ["size", "drill", "pair",
                                        "type_first_micro"], True),
        ("type_micro,size,drill,pair", ["type_first_micro", "size", "drill",
                                        "pair"], True),
        ("pair,size,drill,type_micro", ["pair", "size", "drill",
                                        "type_first_micro"], True),
        ("size,drill,pair (no type)", ["size", "drill", "pair"], True),
        ("size,drill,type_micro (no pair)", ["size", "drill",
                                             "type_first_micro"], True),
    ]
    ok = []
    for name, order, allow in orders:
        r = try_order(name, order, allow)
        if r and r[0] == "micro" and r[1] == "F.Cu" and r[2] == "In1.Cu":
            ok.append(name)
    print("\norders that produce a legal F.Cu->In1.Cu microvia:")
    for n in ok:
        print("   ", n)
    if not ok:
        print("    NONE -- microvias cannot be expressed through this API order;")
        print("    the board file must be edited textually instead")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())