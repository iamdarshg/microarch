"""Point every symbol's Footprint property at the file that actually exists.

THE DEFECT

easyeda2kicad writes the part's *display* name into the symbol's Footprint
property -- `TPS51200:VSON-10_L3.0-W3.0-P0.50` -- while the file it writes is
`WSON-10_L3.0-W3.0-P0.50-BL-EP.kicad_mod`. Sixteen components therefore
referenced land patterns that do not exist, and KiCad reports that as
`footprint_link_issues` only: the schematic still plots, the netlist still
exports, and the PCB simply has sixteen parts it cannot place.

Worse, the RK809-5 is spelled `QFN-68_L7.5-W7.5-P0.40-BL-EP` in the symbol
while the real pattern is `QFN-68_L7.0-W7.0-P0.35-BL-EP5.5` -- a 7.5 mm body on
a 0.40 mm pitch, i.e. a land pattern for a different part. A name-vs-file
similarity check would have called that "close enough"; only the file listing
shows it is wrong.

RULE ENFORCED

Each vendored library directory holds the footprints for the parts fetched from
it, and each part library holds exactly one symbol. So the mapping is: library
name -> its .pretty dir -> the .kicad_mod files inside. When a directory has ONE
footprint, that is the answer. When it has several, the symbol's display name
must match one of them by a normalised comparison, and a mismatch raises rather
than guessing -- guessing is how a 0.35 mm-pitch part gets a 0.40 mm pattern.

FORMAT NOTE

easyeda2kicad emits KiCad 6 style, where the property name and value sit on
their own lines:
    (property
      "Footprint"
      "TPS51200:VSON-10_L3.0-W3.0-P0.50"
      (id 2)
    )
An earlier version of this script walked symbol blocks looking for
`(property "Footprint" "..."` on one line and therefore found nothing in every
vendor library while reporting success. The regex below tolerates both.
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PARTS = os.path.join(ROOT, "kicad", "parts")

# Matches both `(property "Footprint" "x")` and the split-line KiCad 6 form.
FP_RE = re.compile(r'\(property\s+"Footprint"\s+"([^"]*)"')


def norm(s):
    """Compare names ignoring case, separators and vendor noise words."""
    s = s.lower()
    for junk in ("_bl_ep", "-bl-ep", "_ep", "-ep"):
        s = s.replace(junk, "")
    return re.sub(r"[^a-z0-9.]", "", s)


def footprints(libdir):
    d = os.path.join(PARTS, libdir + ".pretty")
    if not os.path.isdir(d):
        return []
    return [os.path.splitext(os.path.basename(f))[0]
            for f in sorted(glob.glob(os.path.join(d, "*.kicad_mod")))]


def fix_symbol(path):
    libdir = os.path.splitext(os.path.basename(path))[0]
    names = footprints(libdir)
    if not names:
        return []

    with open(path, encoding="utf-8") as fh:
        text = fh.read()

    changed = []

    def repl(m):
        cur = m.group(1)
        if ":" not in cur:
            return m.group(0)
        cur_lib, cur_name = cur.split(":", 1)
        if os.path.exists(os.path.join(PARTS, cur_lib + ".pretty",
                                       cur_name + ".kicad_mod")):
            return m.group(0)                       # already resolves
        if len(names) == 1:
            target = names[0]
        else:
            hits = [n for n in names if norm(n) == norm(cur_name)]
            if not hits:
                raise AssertionError(
                    "%s: %r has no matching footprint among %s"
                    % (os.path.basename(path), cur_name, names))
            target = hits[0]
        new = "%s:%s" % (libdir, target)
        if new == cur:
            return m.group(0)
        changed.append((cur, new))
        return m.group(0).replace('"%s"' % cur, '"%s"' % new, 1)

    new_text = FP_RE.sub(repl, text)
    if changed:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(new_text)
    return changed


def main():
    total = 0
    for path in sorted(glob.glob(os.path.join(PARTS, "*.kicad_sym"))):
        got = fix_symbol(path)
        if got:
            print(os.path.basename(path))
            for old, new in got:
                print("    %s\n -> %s" % (old, new))
            total += len(got)
    print("\nfootprint properties repointed: %d" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
