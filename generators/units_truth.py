"""Ask the project's own library loader which unit each ball is drawn in.

kicad_sch.pin_units() resolves a library through K.LOCAL_LIBS, which is only
populated by importing `libs` for its side effect. Calling it without that import
looks in KiCad's SYSTEM symbol directory and raises FileNotFoundError, which is
why three previous attempts used hand-rolled parsers and disagreed.
"""
import sys
sys.path.insert(0, "generators")
import libs          # noqa: F401  (registers LOCAL_LIBS)
import kicad_sch as K  # noqa: E402

u = K.pin_units("small-board", "RK3562")
for unit in sorted(u):
    print("unit %-2s %d pins" % (unit, len(u[unit])))

want = ["AF22", "AF23", "AE24", "1R13", "AF15", "AE22", "AG21", "F26"]
for ball in want:
    hits = sorted(un for un in u if ball in u[un])
    print("%-5s %s" % (ball, hits or "NOT PLACED"))

dupes = {}
for unit, pins in u.items():
    for num in pins:
        dupes.setdefault(num, []).append(unit)
print()
print("balls drawn in more than one unit:",
      {k: v for k, v in dupes.items() if len(v) > 1} or "none")
print("distinct balls: %d, placements: %d" % (len(dupes), sum(len(v) for v in dupes.values())))