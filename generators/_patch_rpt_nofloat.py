"""Update the measured-state paragraph in reports/final-report.md after the
floating-copper removal (1140 -> 975 segments, 783 -> 729 open links).

Every number here is re-derived from the board by report_facts.py, so this patch
only moves the prose onto those figures; it does not invent any.

Two things this file exists to prove:
  * a PowerShell @"..."@ here-string containing a backtick-u dies
    ("The Unicode escape sequence is not valid"), so every edit is a .py file;
  * this report is CRLF-delimited, so a text-mode read with newline="\n"
    leaves the \r in place and an anchor written with plain \n never matches.
    Byte-level replacement avoids the question entirely.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "reports", "final-report.md")

OLD = (
    b"   (2026-11-30 07:00): **1140 segments, 440 vias (386 laser microvia + 54\r\n"
    b"   through), 24 zones, `shorting_items = 0`, `unconnected_items = 499`,\r\n"
    b"   DRC 427 violations with 0 errors, 783 open ratsnest links, 71 nets complete of"
)
NEW = (
    b"   (2026-11-30 10:40): **975 segments, 440 vias (386 laser microvia + 54\r\n"
    b"   through), 24 zones, `shorting_items = 0`, `unconnected_items = 499`,\r\n"
    b"   DRC 427 violations with 0 errors, 729 open ratsnest links, 71 nets complete of"
)

TAIL = b"of copper closer than 0.089 mm.**"

NOTE = (
    b"\r\n"
    b"   **165 floating segments were deleted after the first measurement.** They were\r\n"
    b"   islands -- track/via groups touching no pad on any shared layer -- so removing\r\n"
    b"   them cost no connection and dropped the open ratsnest count from 783 to 729\r\n"
    b"   (54 links recovered). The kicad-cli capture above did not move, because its\r\n"
    b"   `track_dangling`/`via_dangling` figures are capped at 199 per rule; the true\r\n"
    b"   census went from 405 dangling segments to 274, measured by\r\n"
    b"   `generators/dangle_count.py`.\r\n"
)


def main():
    d = open(P, "rb").read()
    assert d.count(OLD) == 1, "anchor not found exactly once: %d" % d.count(OLD)
    assert b"165 floating segments were deleted" not in d, "already applied"
    d = d.replace(OLD, NEW, 1)
    a = d.index(NEW)
    b = d.index(TAIL, a) + len(TAIL)
    d = d[:b] + NOTE + d[b:]
    open(P, "wb").write(d)
    print("patched %s" % P)


if __name__ == "__main__":
    main()