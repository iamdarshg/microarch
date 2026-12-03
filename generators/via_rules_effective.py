"""Read the EFFECTIVE via rules out of a board and its project file.

Why a separate reader instead of trusting `rules.py`: four scripts write net
classes into a board (`rules.py` main(), `apply_rules.py`, `pcb_api.py`,
`rebuild_netclasses.py`) and KiCad stores the result in TWO places that mean
different things:

  <board>.kicad_pcb -> (setup ...)      board-level floors, m_MinThroughDrill etc.
  <board>.kicad_pro -> net_settings     per-class via_diameter / via_drill and
                                        microvia_diameter / microvia_drill

`via_drill` is the THROUGH via. The laser microvia is the separate
`microvia_*` pair. A board can therefore look correct in one file and carry an
unbuildable 16:1 through via in the other, which is exactly how 1335 vias at
0.100 mm across 1.60 mm got shipped once.

So this prints, for a given board: the board-level floors, every net class with
both via pairs, and the aspect ratio each one implies on the real stackup. No
writes, no pcbnew mutation.
"""
import json
import os
import sys

import pcbnew

# The cited fabricator rules live in fab_rules.py so that one file owns them
# and this one cannot drift from it. Resolve the path explicitly because this
# script is normally invoked from the repo root by full path.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fab_rules as F  # noqa: E402

THICKNESS = 1.60


def read_pro(board_path):
    stem = os.path.splitext(board_path)[0]
    pro = stem + ".kicad_pro"
    if not os.path.exists(pro):
        return None, pro
    with open(pro, encoding="utf-8") as fh:
        return json.load(fh), pro


def main(argv):
    path = argv[1] if len(argv) > 1 else \
        "kicad/small-board/small-board.kicad_pcb"
    board = pcbnew.LoadBoard(path)
    ds = board.GetDesignSettings()

    print("board: %s" % path)
    print("  copper layers      %d" % board.GetCopperLayerCount())
    print("  thickness          %.3f mm" % pcbnew.ToMM(board.GetDesignSettings().GetBoardThickness()))

    def attr(n):
        for cand in (n,):
            if hasattr(ds, cand):
                return getattr(ds, cand)
        return None

    print("\nboard-level floors (kicad_pcb setup):")
    for name in ("m_MinThroughDrill", "m_MicroViasMinSize", "m_MicroViasMinDrill",
                 "m_ViasMinSize", "m_ViasMinAnnularWidth", "m_MinClearance",
                 "m_TrackMinWidth", "m_HoleClearance", "m_CopperEdgeClearance"):
        v = attr(name)
        if v is None:
            print("  %-22s <absent in this build>" % name)
        else:
            print("  %-22s %.4f mm" % (name, pcbnew.ToMM(v)))

    pro, pro_path = read_pro(path)
    if pro is None:
        print("\nno .kicad_pro beside the board: %s" % pro_path)
        classes = []
    else:
        classes = pro.get("net_settings", {}).get("classes", [])
        print("\nnet classes (%s):" % os.path.basename(pro_path))

    bad = []
    print("  %-9s %6s %6s %8s   %6s %6s %8s" %
          ("class", "via_d", "via_dr", "aspect", "uv_d", "uv_dr", "uv_aspect"))
    for c in classes:
        name = c.get("name", "?")
        vd = c.get("via_diameter")
        vr = c.get("via_drill")
        md = c.get("microvia_diameter")
        mr = c.get("microvia_drill")
        asp = (THICKNESS / vr) if vr else None
        masp = (0.10 / mr) if mr else None
        flag = ""
        # Delegate the verdict instead of repeating a threshold here. This file
        # used to carry its own "> 10.0 is unbuildable", which was my guess: the
        # fabricator's cited ceiling is 16:1 and the binding constraint on a
        # 0.100 mm drill is that a laser cannot drill the whole board at all.
        if vr:
            _kind, ok, why = F.judge("F.Cu", "B.Cu", float(vr))
            if not ok:
                flag = "  UNBUILDABLE through: %s" % why
                bad.append((name, "through", vd, vr, asp))
        if mr:
            _kind, mok, mwhy = F.judge("F.Cu", "In1.Cu", float(mr))
            mring = (float(md) - float(mr)) / 2.0 if md else 0.0
            if not mok:
                flag += "  BAD laser: %s" % mwhy
                bad.append((name, "laser", md, mr, masp))
            elif mring < 0.075 - 1e-9:
                flag += ("  BAD laser ring %.3f < 0.075 (pad %.3f must be >= "
                         "hole %.3f + 0.15)" % (mring, float(md), float(mr)))
                bad.append((name, "laser", md, mr, masp))
        print("  %-9s %6s %6s %8.2f   %6s %6s %8s%s" %
              (name, vd, vr, asp if asp else 0.0, md, mr,
               ("%.2f" % masp) if masp else "-", flag))

    print("\neffective through-via rule for the DSN/router:")
    drills = sorted({c.get("via_drill") for c in classes if c.get("via_drill")})
    dias = sorted({c.get("via_diameter") for c in classes if c.get("via_diameter")})
    print("  distinct through drills: %s" % drills)
    print("  distinct through sizes:  %s" % dias)
    if bad:
        print("\nFAIL: %d class(es) declare a via the cited fabricator will refuse"
              % len(bad))
        for n, k, d, r, a in bad:
            print("  %-9s %s %.3f/%.3f" % (n, k, d, r))
        print("\nCited (JLCPCB HDI FAQ Q6, Q5, Q9 + Rigid PCB Capabilities):\n"
              "  mechanical through/buried aspect <= 16:1, drill >= 0.15 mm;\n"
              "  laser blind 0.075-0.15 mm across a 0.05-0.127 mm dielectric at "
              "<= 1:1;\n"
              "  blind/buried annular ring >= 0.075 mm (pad >= hole + 0.15).\n"
              "0.100 mm is a LASER hole, valid only across one outer dielectric.")
        return 1
    print("\nPASS: every declared via is inside the cited fabricator capability")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))