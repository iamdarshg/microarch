"""Prove `renumber_power_refs.py` both fixes duplicates and is idempotent.

Red/green discipline for a post-pass: a script that renumbers files has two ways
to be wrong and both are silent on a real board --

  * it can FAIL to renumber, leaving two symbols called `#PWR001` (the defect it
    exists to remove), and
  * it can renumber when it should not, assigning new numbers to files that are
    already unique, which would churn 265 references on every run and make every
    downstream diff meaningless.

So this test runs the real script over the real sheets twice. The first run may
change things; the second must print `rewrote 0 token(s)`.

The third case is a synthetic file with the exact shape KiCad writes, because the
real sheets cannot exercise the subtlest case -- `#PWR001` and `#PWR0011` in one
document, where a naive substitution of the shorter token corrupts the longer.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(HERE, "renumber_power_refs.py")
SHEETS = os.path.join(ROOT, "kicad", "small-board")


def run(*args):
    p = subprocess.run([sys.executable, "-X", "utf8", SCRIPT] + list(args),
                       cwd=ROOT, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def count_duplicate_properties():
    seen = {}
    for name in sorted(os.listdir(SHEETS)):
        if not name.endswith(".kicad_sch"):
            continue
        with open(os.path.join(SHEETS, name), encoding="utf-8") as fh:
            text = fh.read()
        for m in re.finditer(r'\(property "Reference" "(#[A-Z]+\d+)"', text):
            seen[m.group(1)] = seen.get(m.group(1), 0) + 1
    return {k: v for k, v in seen.items() if v > 1}


def main():
    rc, out = run("--apply")
    print(out)
    assert rc == 0, "apply pass exited %d" % rc

    dups = count_duplicate_properties()
    assert not dups, "duplicate references remain after --apply: %s" % dups
    print("PASS: no duplicate #PWR/#FLG reference remains (%d distinct checked)"
          % len(set(re.findall(r'\(property "Reference" "(#[A-Z]+\d+)"', "".join(
              open(os.path.join(SHEETS, n), encoding="utf-8").read()
              for n in os.listdir(SHEETS) if n.endswith(".kicad_sch"))))))

    rc, out = run("--apply")
    assert rc == 0, "second apply pass exited %d" % rc
    assert "rewrote 0 token(s)" in out, (
        "second run was not a no-op, so the script is not idempotent:\n%s" % out)
    print("PASS: second run rewrote 0 tokens -- idempotent")

    # Synthetic case: the shorter token must not eat the longer one.
    sys.path.insert(0, HERE)
    import renumber_power_refs as R
    sample = ('(property "Reference" "#PWR001")\n'
              '(property "Reference" "#PWR0011")\n'
              '(reference "#PWR001")\n'
              '(reference "#PWR0011")\n')
    out_text, n = R.renumber(sample, {})
    got = re.findall(r'"(#PWR\d+)"', out_text)
    # #PWR001 keeps its number (it is the first) and #PWR0011 becomes #PWR002, so
    # exactly two substitutions happen, one on each of #PWR0011's two spellings.
    assert sorted(set(got)) == ["#PWR001", "#PWR002"], \
        "expected #PWR001 and #PWR002, got %s" % sorted(set(got))
    assert n == 2, "expected 2 substitutions in the sample, got %d" % n
    # The failure this guards: substituting #PWR001 first would rewrite the
    # first eight characters of #PWR0011 and leave a dangling "1" behind, i.e.
    # "#PWR0021" or a bare "1" on its own line. Check the exact expected text.
    expected = ('(property "Reference" "#PWR001")\n'
                '(property "Reference" "#PWR002")\n'
                '(reference "#PWR001")\n'
                '(reference "#PWR002")\n')
    assert out_text == expected, (
        "token boundary broken, expected:\n%s\ngot:\n%s" % (expected, out_text))
    print("PASS: #PWR001 and #PWR0011 both survive as distinct names -> %s"
          % sorted(set(got)))

    print("ALL POWER-REFERENCE TESTS PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())