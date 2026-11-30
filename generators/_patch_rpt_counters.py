"""Refresh the stale three-counters paragraph in reports/final-report.md.

Numbers measured 2026-11-30 07:25 on kicad/small-board/small-board.kicad_pcb:
  DRC unconnected_items = 499, GetUnconnectedCount(False) = 783,
  route_coverage tally = 71 complete / 174 partial / 33 untouched of 278 multi-pad nets.
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"

HEAD = "   (one per disconnected group); `GetConnectivity().GetUnconnectedCount()` ="
TAIL = '"complete" in any useful sense.'

NEW = """   (one per disconnected group); `GetConnectivity().GetUnconnectedCount()` = 783
   (one per missing ratsnest link; higher because a group can hold several);
   `route_coverage.py` = **71 nets complete of 278** (one per net, which is the
   only one that answers "how much of the design is routed"). Never quote one as
   another. 278 is the count of nets with **two or more pads**; the board's nets
   that are single-pad cannot be "complete" in any useful sense."""


def main():
    s = io.open(P, encoding="utf-8").read()
    assert s.count(HEAD) == 1, "head anchor count %d" % s.count(HEAD)
    a = s.index(HEAD)
    b = s.index(TAIL, a) + len(TAIL)
    s2 = s[:a] + NEW + s[b:]
    io.open(P, "w", encoding="utf-8", newline="\n").write(s2)
    print("refreshed three-counters paragraph")


if __name__ == "__main__":
    main()