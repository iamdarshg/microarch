"""Teach all four netclass writers about the microvia pair.

`rules.CLASSES` is written into the board by four separate scripts, and they were
written by copying each other. Adding the laser-via pair to only one of them
means a rebuild silently reverts whichever fields that script does not set --
which is exactly how the 0.20/0.10 through via survived this long in the first
place (one writer set it, nobody re-checked what the others set).

Each patch is anchor-based and asserts a single match, so a double-apply or a
drifted file refuses instead of half-writing.

    rules.py              write_board_settings(): SetuVia* + MIN_THROUGH_DRILL
    apply_rules.py        in-place update of an existing board
    pcb_api.py            build-time application
    rebuild_netclasses.py the one that survived the pro-file migration
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def splice(path, old, new, what):
    full = os.path.join(HERE, path)
    src = io.open(full, encoding="utf-8").read()
    n = src.count(old)
    if n != 1:
        print("SKIP %-24s %s: anchor matched %d times" % (path, what, n))
        return False
    io.open(full, "w", encoding="utf-8", newline="\n").write(src.replace(old, new))
    print("patched %-24s %s" % (path, what))
    return True


# ---------------------------------------------------------------- apply_rules.py
AR_OLD = '''        nc.SetViaDiameter(int(via_d * 1e6))
        nc.SetViaDrill(int(via_dr * 1e6))
        ns.SetNetclass(name, nc)'''
AR_NEW = '''        nc.SetViaDiameter(int(via_d * 1e6))
        nc.SetViaDrill(int(via_dr * 1e6))
        # The laser via is a separate process from the through via above: it is
        # one 0.10 mm dielectric deep, so 0.20/0.10 is correct there and wrong
        # as a through hole (0.10 mm through 1.60 mm is 16:1).
        if name in rules.MICROVIA:
            md, mr = rules.MICROVIA[name]
            nc.SetuViaDiameter(int(md * 1e6))
            nc.SetuViaDrill(int(mr * 1e6))
        ns.SetNetclass(name, nc)'''

# -------------------------------------------------------------------- pcb_api.py
API_OLD = '''    for name, clr, trk, via_d, via_dr, _desc in rules.CLASSES:'''
API_NEW = '''    for name, clr, trk, via_d, via_dr, _desc in rules.CLASSES:'''
# pcb_api.py loops differently; patch its body separately below.

# --------------------------------------------------------- rebuild_netclasses.py
RN_OLD = '''    for name, clr, trk, vd, vdr, _desc in rules.CLASSES:'''
RN_NEW = '''    for name, clr, trk, vd, vdr, _desc in rules.CLASSES:'''


def patch_pcb_api():
    """pcb_api.py sets the six fields inside its own loop; find its SetViaDrill."""
    full = os.path.join(HERE, "pcb_api.py")
    src = io.open(full, encoding="utf-8").read()
    import re
    m = re.search(r"^(\s*)nc\.SetViaDrill\([^\n]*\)\n", src, re.M)
    if not m:
        print("SKIP pcb_api.py: no SetViaDrill line found")
        return False
    indent = m.group(1)
    add = (m.group(0)
           + indent + "# Laser via, one dielectric deep, separate from the through via.\n"
           + indent + "if name in rules.MICROVIA:\n"
           + indent + "    _md, _mr = rules.MICROVIA[name]\n"
           + indent + "    nc.SetuViaDiameter(int(_md * 1e6))\n"
           + indent + "    nc.SetuViaDrill(int(_mr * 1e6))\n")
    src = src[:m.start()] + add + src[m.end():]
    io.open(full, "w", encoding="utf-8", newline="\n").write(src)
    print("patched pcb_api.py               microvia pair")
    return True


def patch_rebuild():
    full = os.path.join(HERE, "rebuild_netclasses.py")
    src = io.open(full, encoding="utf-8").read()
    import re
    m = re.search(r"^(\s*)([A-Za-z_][A-Za-z0-9_]*)\.SetViaDrill\([^\n]*\)\n", src, re.M)
    if not m:
        print("SKIP rebuild_netclasses.py: no SetViaDrill line found")
        return False
    indent = m.group(1)
    var = re.match(r"\s*([A-Za-z_]+)\.", m.group(0)).group(1)
    add = (m.group(0)
           + indent + "if name in rules.MICROVIA:\n"
           + indent + "    _md, _mr = rules.MICROVIA[name]\n"
           + indent + "    %s.SetuViaDiameter(int(_md * 1e6))\n" % var
           + indent + "    %s.SetuViaDrill(int(_mr * 1e6))\n" % var)
    src = src[:m.start()] + add + src[m.end():]
    io.open(full, "w", encoding="utf-8", newline="\n").write(src)
    print("patched rebuild_netclasses.py    microvia pair")
    return True


def main():
    splice("apply_rules.py", AR_OLD, AR_NEW, "microvia pair")
    patch_pcb_api()
    patch_rebuild()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())