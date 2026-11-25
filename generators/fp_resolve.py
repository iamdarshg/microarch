"""Resolve a footprint id to one that actually exists on disk.

WHY THIS IS IN THE EMITTER AND NOT IN THE CALLERS

`comp(footprint=...)` accepted any string. Sixteen of them pointed at files that
do not exist -- `TPS51200:VSON-10_L3.0-W3.0-P0.50`, `RK809-5:QFN-68_L7.5-W7.5-
P0.40-BL-EP`, `AFC01-S30FCA:SMD,P=0.5mm,Surface Mount，Right Angle` -- because
the display name a vendor publishes is not the filename its CAD exporter writes.
Nothing failed: the schematic plotted, the netlist exported, and the PCB would
have had sixteen parts with no land pattern.

Two of these were not merely misspelled. `RK809-5:QFN-68_L7.5-W7.5-P0.40-BL-EP`
describes a **7.5 mm body on 0.40 mm pitch** while the real part is
**7.0 mm on 0.35 mm** (`QFN-68_L7.0-W7.0-P0.35-BL-EP5.5`), and
`TS3USB221:UQFN-10_L2.0-W1.5-P0.40-BL` is really 0.50 mm pitch. A rename is not
enough for those; the resolved file is the only honest answer.

RESOLUTION ORDER
1. The id already resolves under a vendored `.pretty` or a KiCad system library.
2. The library is vendored and holds exactly one footprint -> use it.
3. The library is vendored and holds several -> normalised name match, else raise.
4. Unknown library with standard-library geometry in its name -> try the common
   KiCad libraries by preferring a file whose name normalises to the request.

Raising is deliberate: a wrong land pattern on a 0.35 mm-pitch BGA/QFN is worse
than a build that stops.
"""
import glob
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PARTS = os.path.join(ROOT, "kicad", "parts")
KICAD_FP = r"C:\Program Files\KiCad\9.0\share\kicad\footprints"

# Libraries that live in the KiCad installation rather than in kicad/parts.
_SYS_CACHE = None


def _sys_libs():
    global _SYS_CACHE
    if _SYS_CACHE is None:
        _SYS_CACHE = {}
        if os.path.isdir(KICAD_FP):
            for d in sorted(os.listdir(KICAD_FP)):
                if d.endswith(".pretty"):
                    _SYS_CACHE[d[:-7]] = os.path.join(KICAD_FP, d)
    return _SYS_CACHE


def _names(d):
    return [os.path.splitext(os.path.basename(f))[0]
            for f in sorted(glob.glob(os.path.join(d, "*.kicad_mod")))]


def norm(s):
    s = s.lower()
    for junk in ("_bl_ep", "-bl-ep", "_ep", "-ep"):
        s = s.replace(junk, "")
    return re.sub(r"[^a-z0-9.]", "", s)


def exists(lib_id):
    if ":" not in lib_id:
        return False
    lib, name = lib_id.split(":", 1)
    vend = os.path.join(PARTS, lib + ".pretty", name + ".kicad_mod")
    if os.path.exists(vend):
        return True
    sys_lib = _sys_libs().get(lib)
    if sys_lib:
        return os.path.exists(os.path.join(sys_lib, name + ".kicad_mod"))
    return False


def resolve(lib_id, ref=""):
    """Return a lib_id whose land pattern exists, or raise."""
    if exists(lib_id):
        return lib_id
    if ":" not in lib_id:
        raise AssertionError(
            "%s: footprint %r is not a lib_id" % (ref, lib_id))
    lib, name = lib_id.split(":", 1)

    vend = os.path.join(PARTS, lib + ".pretty")
    if os.path.isdir(vend):
        names = _names(vend)
        if len(names) == 1:
            return "%s:%s" % (lib, names[0])
        hits = [n for n in names if norm(n) == norm(name)]
        if len(hits) == 1:
            return "%s:%s" % (lib, hits[0])
        raise AssertionError(
            "%s: %r has no unique footprint in %s (candidates %s)"
            % (ref, name, lib, names))

    # Unknown vendored library: search every vendored library for the name, then
    # every KiCad system library. A unique hit is the answer; ambiguity raises.
    for d in glob.glob(os.path.join(PARTS, "*.pretty")):
        names = _names(d)
        hits = [n for n in names if norm(n) == norm(name)]
        if len(hits) == 1:
            return "%s:%s" % (os.path.basename(d)[:-7], hits[0])
    for syslib, d in _sys_libs().items():
        names = _names(d)
        hits = [n for n in names if norm(n) == norm(name)]
        if len(hits) == 1:
            return "%s:%s" % (syslib, hits[0])

    raise AssertionError(
        "%s: cannot resolve footprint %r to any file on disk" % (ref, lib_id))
