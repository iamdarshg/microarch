"""Forwarder: the aspect numbers now live in fab_rules.py with their citations.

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
