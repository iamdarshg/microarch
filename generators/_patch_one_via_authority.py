"""Retire the guessed aspect numbers; leave one authority (fab_rules.py).

`test_via_aspect.py` asserted MAX_ASPECT = 10.0 and hard-coded the laser depth,
`rules.py` explained itself as "8:1 standard, 10:1 premium", and
`via_classes.py` printed the same. All three were my guesses. The fabricator's
published rule is 16:1 for mechanical through/buried holes, and the real
constraint on a 0.100 mm drill is that a laser cannot drill a 1.60 mm board at
all -- not that 16:1 is too tight.

Left alone they are worse than useless: a test going green on a rule nobody
agrees to is how "7 of 8 classes are unbuildable" got written into a commit
message when the actual finding was different. So this script:

  1. turns test_via_aspect.py into a forwarder to test_via_declared.py, so the
     established path still runs and still reports, but from the cited rules;
  2. corrects the prose in rules.py, via_classes.py and _patch_via_aspect.py to
     say 16:1 and to stop asserting the laser depth from memory.

Every edit is anchored and asserts exactly one match, so a half-applied run
refuses instead of leaving a file that looks patched.
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def path(rel):
    return os.path.join(ROOT, rel)


def splice(rel, old, new, what):
    p = path(rel)
    s = io.open(p, encoding="utf-8").read()
    n = s.count(old)
    if n != 1:
        raise SystemExit("FAIL: %s: %r matched %d times, expected 1"
                         % (rel, what, n))
    io.open(p, "w", encoding="utf-8", newline="\n").write(s.replace(old, new))
    print("  patched %-28s %s" % (rel, what))


FORWARDER = '''"""Forwarder: the aspect numbers now live in fab_rules.py with their citations.

This file used to assert `MAX_ASPECT = 10.0` and a 0.14 mm laser depth. Both were
guesses, and because they sat in a test they read as authoritative: the suite went
green against a rule no fabricator had agreed to. JLCPCB -- the shop this board is
quoted against -- publishes 16:1 for mechanical through/buried holes and 0.075-0.15
mm for a laser blind via, so the guess was wrong in two directions at once.

The real assertion now lives in `test_via_declared.py`, which reads the DECLARED
values out of `generators/rules.py` and compares them against `generators/fab_rules.py`
(one file, each rule carrying its URL). This file keeps its name so any command or
habit that runs it still works, and it runs the real test.
"""
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "test_via_declared.py")

# run_path propagates the SystemExit the target raises from sys.exit(main()), so
# the exit code arrives without any wrapper arithmetic.
runpy.run_path(TARGET, run_name="__main__")
'''


def main():
    # 1. test_via_aspect.py becomes a forwarder. runpy raises SystemExit itself
    #    when the target calls sys.exit, so the expression above never runs.
    p = path("generators/test_via_aspect.py")
    io.open(p, "w", encoding="utf-8", newline="\n").write(FORWARDER)
    print("  rewrote   generators/test_via_aspect.py as a forwarder")

    # 2. rules.py: the comment's arithmetic stays (8.0:1 is what 0.45/0.20 gives)
    #    but the ceiling it cites was wrong.
    splice("generators/rules.py",
           "# aspect, premium 10:1, so 1.60 / 0.20 = 8.0:1 is the geometry to hold and",
           "# aspect (the cited ceiling is 16:1, see fab_rules.py), so 1.60 / 0.20 =",
           "8:1/10:1 comment -> cited 16:1")
    splice("generators/rules.py",
           "# mechanical number, and the one the fabricator will actually quote.",
           "# mechanical number and the one the fabricator will actually quote. 8:1 is\n"
           "# chosen deliberately: it is the standard tier, well inside the cited 16:1,\n"
           "# so the quote cannot depend on a premium process.",
           "8:1 rationale")

    # 3. via_classes.py prints a capability claim to the operator.
    splice("generators/via_classes.py",
           'print("  typical mechanical capability is 8:1 standard, 10:1 with a premium;")',
           'print("  cited ceiling is 16:1 mechanical (JLCPCB HDI FAQ Q6); 8:1 is the '
           'standard tier;")',
           "capability line")

    # 4. The patch script's own docstring, so a rerun cannot re-teach the guess.
    splice("generators/_patch_via_aspect.py",
           "is 8:1, premium 10:1; laser microvias reach roughly one dielectric layer. **No",
           "is 8:1; the cited ceiling is 16:1 (JLCPCB HDI FAQ Q6), and a laser microvia",
           "docstring line 1")
    splice("generators/_patch_via_aspect.py",
           "# aspect, premium 10:1, so 1.60 / 0.20 = 8.0:1 is the geometry to hold and",
           "# aspect (cited ceiling 16:1, see fab_rules.py), so 1.60 / 0.20 = 8.0:1 and",
           "docstring line 2")

    print("\nOK: one authority (generators/fab_rules.py); the guesses are gone")


if __name__ == "__main__":
    main()