"""Make the packer hand unplaceable parts to a tray instead of raising.

The user asked (2026-12-01): "if you want me to place something i need you put
those outside the outline for me to move in." A script that raises AssertionError
on a part with no legal rectangle is right for a CI job and useless for a human
who is willing to place six parts by hand.

Three edits, each anchored once and asserted, because a patch that silently
matches nothing is how an earlier floorplan "fix" did nothing at all:

  1. pack.pack_side: record the refusal in REFUSED and move on.
  2. pack.build: clear REFUSED at the start of every build.
  3. make_pcb: after the refiner, park every refused part in a tray to the
     right of the outline and write work/unplaced.json for the report tool.

Parking happens AFTER refine on purpose: the tray sits outside Edge.Cuts, so if
the annealer were given those parts it could either drag them back into the
middle of a floorplan we have just fixed, or waste every iteration on a move it
must reject. They are the user's to place, so nothing should optimise them.
"""
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = os.path.join(ROOT, "generators", "pack.py")
MK = os.path.join(ROOT, "generators", "make_pcb.py")

# ---------------------------------------------------------------- pack.py (1)
OLD1 = '''        if best is None:
            raise AssertionError(
                "%s (%.2f x %.2f mm) does not fit on side %s; "
                "%d rectangles already placed there"
                % (ref, sizes[ref][0], sizes[ref][1], side, len(taken)))
        x, y, rot, w, h = best'''

NEW1 = '''        if best is None:
            # NOT A FAILURE ANY MORE. The user places these by hand, so record
            # the refusal with the geometry the tray needs and move on. Raising
            # here is what stopped the whole board rebuild over six small parts.
            REFUSED.append({"ref": ref, "side": side,
                            "w": round(sizes[ref][0], 2),
                            "h": round(sizes[ref][1], 2),
                            "why": "no free %.2f x %.2f mm on either side at "
                                   "either rotation"
                                   % (sizes[ref][0], sizes[ref][1])})
            continue
        x, y, rot, w, h = best'''

# ---------------------------------------------------------------- pack.py (2)
OLD2 = '''    offs = offs or {}
    fixed = {}'''
NEW2 = '''    offs = offs or {}
    del REFUSED[:]
    fixed = {}'''

# --------------------------------------------------------- module global (1b)
OLD3 = "def pack_side("
NEW3 = '''# Parts with no legal site, in build order. Cleared at the start of every
# build() so a second call cannot inherit the first call's refusals.
REFUSED = []


def pack_side('''

# ------------------------------------------------------------- make_pcb.py (3)
OLD4 = '''    got, probs, th = pcb_api.build(c, n, placed, BOARD_SIZE, OUT)'''
NEW4 = '''    # ---------------------------------------------------------------- tray
    # Park every refused part OUTSIDE the outline, in a single column to the
    # right of the board, so the user can drag it in. 6 mm clear of Edge.Cuts
    # so no part in the tray trips an edge-clearance rule while it waits.
    if getattr(pack, "REFUSED", None):
        import json
        tray_x = BOARD_SIZE[0] + 6.0
        tray_y = 4.0
        for d in pack.REFUSED:
            placed[d["ref"]] = (tray_x + d["w"] / 2.0, tray_y + d["h"] / 2.0,
                                0, d["side"])
            tray_y += max(d["h"], 8.0) + 4.0
        print("tray: %d part(s) parked outside the outline: %s"
              % (len(pack.REFUSED),
                 ", ".join(d["ref"] for d in pack.REFUSED)), flush=True)
        p = os.path.join(os.path.dirname(OUT), "..", "..", "work",
                         "unplaced.json")
        p = os.path.abspath(p)
        if not os.path.isdir(os.path.dirname(p)):
            os.makedirs(os.path.dirname(p))
        io.open(p, "w", encoding="utf-8").write(
            json.dumps(pack.REFUSED, indent=1))

    got, probs, th = pcb_api.build(c, n, placed, BOARD_SIZE, OUT)'''

# ---------------------------------------------------------------------- apply
s = io.open(PACK, encoding="utf-8").read()
for old, new in ((OLD1, NEW1), (OLD2, NEW2), (OLD3, NEW3)):
    assert s.count(old) == 1, "pack.py anchor %r found %d times" % (
        old.splitlines()[0][:40], s.count(old))
    s = s.replace(old, new)
io.open(PACK, "w", encoding="utf-8", newline="\n").write(s)
print("patched pack.py (3 anchors)")

m = io.open(MK, encoding="utf-8").read()
assert m.count(OLD4) == 1, "make_pcb.py anchor found %d times" % m.count(OLD4)
m = m.replace(OLD4, NEW4)
if "import io" not in m.split("\n\n")[0] and "\nimport io\n" not in m:
    m = m.replace("import os\nimport sys", "import io\nimport os\nimport sys", 1)
io.open(MK, "w", encoding="utf-8", newline="\n").write(m)
print("patched make_pcb.py (1 anchor)")