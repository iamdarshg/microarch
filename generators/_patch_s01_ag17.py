"""One-shot: AG17 was still in SYS_NC, so the override and the NC cancelled out.

`wire_soc_unit` applies `ncs` after `overrides`, so a ball listed in both ends up
no-connected -- and the assert caught it (`AssertionError: AG17`) instead of
letting a silent open pin through. Remove AG17 from the NC list; it is now
BT_HOST_WAKE.
"""
import io

P = "generators/sheet_01_soc.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''        "AF17", "1R11", "AG17", "AE16",'''
NEW = '''        "AF17", "1R11", "AE16",'''
assert s.count(OLD) == 1, s.count(OLD)
s = s.replace(OLD, NEW)
io.open(P, "w", encoding="utf-8").write(s)
print("patched: AG17 removed from SYS_NC")