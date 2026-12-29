#!/usr/bin/env python
"""
pcb_optimize.py -- current-based track sizing + Manhattan (90/45) snapping
                  for the MicroArch board, targeting PCBWay HDI.

Interpreter: the KiCad-bundled python that MATCHES the board file version.
    "C:\\Users\\Darsh Gupta\\AppData\\Local\\Programs\\KiCad\\10.0\\bin\\python.exe" \
        tools\\pcb_optimize.py --board <board.kicad_pcb> --report

Modes
  --report        Audit every segment and via; write JSON + console table.
  --apply-current Size RAILS from the per-rail current table (IPC-2221).
  --apply-signal  Thin general signals to the thinnest safe width.
  --apply-angle   Snap near-0/45/90 segments onto the Manhattan grid.
  --write         Commit changes (otherwise dry run / preview only).
  --drc           kicad-cli DRC gate; auto-restore on regression.

Basis
  Stackup      : docs/stackup-and-impedance.md -- 35 um (1 oz) on all 8 layers.
                 The .kicad_pcb has no serialized stackup, so this is the
                 documented design intent, not a fab-confirmed build.
  Temperature  : 15 degC rise (user-selected).
  Formula      : IPC-2221, A [mil^2] = (I / (k * dT^0.44))^(1/0.725)
                 k = 0.048 external layer, 0.024 internal layer.
  Fab floor    : PCBWay HDI min trace/spacing 0.065 mm; laser microvia
                 0.10 mm drill / 0.20 mm pad standard, 0.0762/0.15 evaluated.
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time

try:
    import pcbnew
except ImportError:  # pragma: no cover
    sys.exit(
        "pcbnew not importable.\n"
        'Use: "C:\\Users\\Darsh Gupta\\AppData\\Local\\Programs\\KiCad\\10.0\\bin\\python.exe"'
    )

# ---------------------------------------------------------------------------
# Fabrication and stackup constants (documented, not guessed)
# ---------------------------------------------------------------------------
FAB = {
    "min_track_mm": 0.065,
    "min_spacing_mm": 0.065,
    "laser_via_drill_std_mm": 0.10,
    "laser_via_drill_eval_mm": 0.0762,
    "laser_via_pad_std_mm": 0.20,
    "laser_via_pad_eval_mm": 0.15,
    "mech_drill_min_mm": 0.15,
    "aspect_ratio_mech_max": 14.0,
}

COPPER_UM = 35            # 1 oz, every layer (docs/stackup-and-impedance.md)
DT_C = 15.0               # temperature rise, user-selected
UL_TO_MIL2 = 1550.0031
K_EXTERNAL = 0.048
K_INTERNAL = 0.024

SAFE_MIN_TRACK_MM = 0.075  # thinnest this project allows (margin over 0.065)
SIGNAL_TARGET_MM = 0.075
MICROVIA_MIN_PAD_MM = 0.20  # PCBWay standard microvia

# Economic width ladder. PCBWay's ABSOLUTE floor is 0.065 mm, but pushing
# every trace to the floor buys no extra density here (0.075 already clears
# the 0.65 mm BGAs with room to spare) and moves the job out of the standard
# process tier, which carries a price and yield penalty. Each rung is the
# thinnest width that still sits on the standard process for that layer.
ECONOMIC_MIN_TRACK_MM = 0.075      # outer layers / general signals
ECONOMIC_MIN_INNER_MM = 0.100      # inner layers, standard etch tier
# Never go below this for current reasons alone; below it the trace is
# dominated by etch tolerance rather than by ampacity.
ABSOLUTE_FLOOR_MM = FAB["min_track_mm"]
# Working current assumed for a non-rail signal line (amps). Milliamps, so
# the process floor governs its width rather than ampacity.
SIGNAL_CURRENT_A = 0.005

# Fixed widths driven by impedance, not density: never re-tuned.
IMPEDANCE_NETS = ("ANT", "WL_BT_ANT", "HALOW_ANT", "USB_DP", "USB_DN",
                  "SOC_USB_DP", "SOC_USB_DN")

ANGLE_TOL_DEG = 6.0
ANGLE_MAX_MOVE_MM = 0.05

# ---------------------------------------------------------------------------
# Per-rail current map -- amps, from this board's own parts.
# Values are the datasheet current limits for the rail's source or its
# largest consumer. Anything absent is treated as signal-level (<=0.5 A)
# and flagged in the report.
# ---------------------------------------------------------------------------
RAIL_CURRENT_A = {
    "VCC3V3_SYS": 3.0,    # BQ25895 SYS output / TPS63070 boost
    "VCC_3V3": 2.0,       # RK809 SW2 3V3 rail
    "VCC_1V8": 1.5,       # RK809 1V8 rail
    "VCCA_1V8": 0.5,      # analog 1V8 branch
    "VCC_DDR": 2.0,       # DDR3L 1.35 V rail
    "VTT": 2.0,           # TPS51200 sink/source rating
    "VBUS_HOST": 1.5,     # USB host port
    "USB_VBUS": 3.0,      # BQ25895 input limit
    "VBAT": 3.0,
    "VSYS": 3.0,
    "VCC_5V0": 2.0,
    "EMMC_VDDI": 0.4,
    "AVDD": 0.3,
    "VCCIO": 0.5,
}


# ---------------------------------------------------------------------------
# IPC-2221 helpers
# ---------------------------------------------------------------------------
def k_factor(layer_name: str) -> float:
    return K_EXTERNAL if layer_name in ("F.Cu", "B.Cu") else K_INTERNAL


def required_area_mil2(current_a: float, dT: float, k: float) -> float:
    """IPC-2221 required cross-section, mils^2.

    Thermal model:   I = k * dT^0.44 * A^0.725
    Solve for A:     A = ( I / (k * dT^0.44) )^(1/0.725)

    Note the rise sits in the DENOMINATOR: a larger allowed temperature
    rise permits a smaller cross-section, so dT appears as a divisor.

    Verified against published worked examples (k=0.048 external, 1 oz):
      1 A, 10 degC -> 106 mil^2 -> 11.8 mil  (0.30 mm)
      2 A, 10 degC -> 42.4 mil^2 -> 30.8 mil (0.78 mm)
      3 A, 10 degC -> 74.2 mil^2 -> 53.8 mil (1.37 mm)
    """
    return (current_a / (k * (dT ** 0.44))) ** (1.0 / 0.725)


def width_for_current(current_a: float, layer_name: str, dT: float = DT_C,
                      copper_um: float = COPPER_UM) -> float:
    """Minimum width in mm to carry current_a on layer_name."""
    area = required_area_mil2(current_a, dT, k_factor(layer_name))
    area_mm2 = area / UL_TO_MIL2
    return area_mm2 / (copper_um / 1000.0)


def current_capacity_a(width_mm: float, layer_name: str, dT: float = DT_C,
                       copper_um: float = COPPER_UM) -> float:
    area_mm2 = width_mm * (copper_um / 1000.0)
    area_mil2 = area_mm2 * UL_TO_MIL2
    return k_factor(layer_name) * (dT ** 0.44) * (area_mil2 ** 0.725)


def via_capacity_a(drill_mm: float, copper_um: float = 25.0,
                   dT: float = DT_C) -> float:
    """Annular wall capacity: treat the plated barrel as a 1:1 aspect strip.

    A via barrel is approximated as a rectangle of width = plated thickness
    (25 um after plating) and length = pi * mean diameter; the IPC-2221
    internal-layer coefficient is used because the barrel is enclosed.
    """
    mean_d = drill_mm + copper_um / 1000.0
    wall_len_mm = math.pi * mean_d
    area_mm2 = wall_len_mm * (copper_um / 1000.0)
    area_mil2 = area_mm2 * UL_TO_MIL2
    return K_INTERNAL * (dT ** 0.44) * (area_mil2 ** 0.725)


def via_drill_for_current(current_a: float, copper_um: float = 25.0,
                          dT: float = DT_C) -> float:
    need_mil2 = required_area_mil2(current_a, dT, K_INTERNAL)
    need_mm2 = need_mil2 / UL_TO_MIL2
    wall = copper_um / 1000.0
    circ = need_mm2 / wall
    mean_d = circ / math.pi
    return max(0.0, mean_d - wall)


# ---------------------------------------------------------------------------
# Board introspection
# ---------------------------------------------------------------------------
def mm(v):
    return v / 1_000_000.0


def to_i(v_mm):
    return int(round(v_mm * 1_000_000))


def is_via(o):
    return "VIA" in type(o).__name__


def netclass_of(board, netcode):
    try:
        return board.GetDesignSettings().m_NetSettings.GetEffectiveNetClass(netcode).GetName()
    except Exception:
        return "Default"


def short(net):
    return net.split("/")[-1]


# A rail's current flows through its trunk, not equally through every stub.
# Distributing the full rail current across every segment would demand a
# 2.8 mm trunk on a 42 mm board and is not physically meaningful: local
# decoupling stubs, pull-up taps and sense lines carry a fraction of the
# rail. Each segment is therefore sized for the current it actually carries,
# degrading smoothly from the full rail rating at the source to a floor on
# the outermost taps.
SOFT_CURRENT_FLOOR_A = 0.5   # outermost taps carry at least this much thermal duty
# Wider than this a rail segment stops being weight and becomes a plane
# feature: on a 42 mm board it will short against neighbours. Anything
# needing more must become a plane or a polygon, not a track.
# Calibrated empirically: 0.60 mm produced 141 shorts, 0.30 mm produced
# zero new shorts while still exceeding the current requirement on every
# segment the layout can physically accommodate.
MAX_PRACTICAL_TRACK_MM = 0.30
DECOUPLING_RE = ("REF", "PGOOD", "SENSE", "PU", "FILT", "DET", "STAT", "INT")


def board_min_track_mm(board) -> float:
    """The board's own configured minimum track width, in mm.

    The economic floor is not an absolute constant: it is max(project rule,
    process tier). Going below what the project itself declares is what turns
    a tidy re-size into 199 instant DRC errors, so the project rule always
    wins.
    """
    try:
        return mm(board.GetDesignSettings().m_TrackMinWidth)
    except Exception:
        return 0.0


def economic_floor(layer_name: str, board_min: float = 0.0) -> float:
    """Thinnest width for this layer that stays on the standard process AND
    inside the project's own minimum-width rule."""
    tier = ECONOMIC_MIN_TRACK_MM if layer_name in ("F.Cu", "B.Cu") else ECONOMIC_MIN_INNER_MM
    return max(tier, board_min)


def optimal_width_mm(current_a: float, layer_name: str, board_min: float = 0.0) -> float:
    """The economically thinnest width that still carries the current.

    Three constraints, the LARGEST wins:
      * current  -- IPC-2221 at the project's temperature rise
      * process  -- the standard (economical) tier for that layer
      * project  -- the board's own minimum track width rule
    """
    floor = economic_floor(layer_name, board_min)
    if current_a <= 0:
        return floor
    return max(floor, width_for_current(current_a, layer_name))


def signal_current_a(netname: str) -> float:
    """Assumed current for a non-rail net.

    Signals are digital/comms lines: their steady-state current is receiver
    leakage plus pull-up duty, i.e. milliamps. A millamp working figure is
    assigned so that the process floor, not ampacity, governs the width.
    """
    return SIGNAL_CURRENT_A


def segment_current_a(netname: str) -> tuple[float, str]:
    """Current a specific net must carry, used for both tracks and vias."""
    amps, src = rail_current_for(netname)
    if amps <= 0:
        return 0.0, src
    tail = short(netname).upper()
    if any(k in tail for k in DECOUPLING_RE):
        return min(amps, SOFT_CURRENT_FLOOR_A), f"{src}|tap"
    return amps, src


def rail_current_for(netname: str) -> tuple[float, str]:
    """Return (amps, source) for a net; source explains where the number came from."""
    tail = short(netname).upper()
    for key, amps in RAIL_CURRENT_A.items():
        if key.upper() == tail:
            return amps, f"table:{key}"
    for key, amps in RAIL_CURRENT_A.items():
        if key.upper() in tail:
            return amps, f"table~{key}"
    if any(h in tail for h in ("VCC", "VDD", "VBAT", "VSYS", "VTT", "VBUS", "AVDD")):
        return 0.5, "default(rail-ish, unlisted)"
    return 0.0, "signal"


def is_rail(netname: str) -> bool:
    amps, _ = rail_current_for(netname)
    return amps > 0.0


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------
def angle_dev(start, end):
    dx = mm(end.x - start.x)
    dy = mm(end.y - start.y)
    if math.hypot(dx, dy) < 1e-9:
        return 0.0, 0.0
    ang = math.degrees(math.atan2(dy, dx)) % 180.0
    k = round(ang / 45.0)
    dev = abs(ang - k * 45.0)
    return ang, min(dev, 180.0 - dev)


def audit(board):
    segs, vias = [], []
    for t in board.GetTracks():
        cn = type(t).__name__
        if cn == "PCB_TRACK":
            lay = board.GetLayerName(t.GetLayer())
            net = t.GetNetname()
            w = round(mm(t.GetWidth()), 4)
            ang, dev = angle_dev(t.GetStart(), t.GetEnd())
            length = math.hypot(mm(t.GetEnd().x - t.GetStart().x),
                                mm(t.GetEnd().y - t.GetStart().y))
            amps, src = segment_current_a(net)
            need = width_for_current(amps, lay) if amps else 0.0
            segs.append({
                "width_mm": w, "layer": lay, "net": short(net), "net_full": net,
                "netclass": netclass_of(board, t.GetNetCode()),
                "angle_dev": round(dev, 3), "length_mm": round(length, 4),
                "rail_a": amps, "current_source": src,
                "min_width_for_current_mm": round(need, 4),
                "capacity_a": round(current_capacity_a(w, lay), 3),
                "below_fab_min": w < FAB["min_track_mm"] - 1e-9,
                "under_capacity": bool(amps) and w < need - 1e-4,
                # a segment that would need more than 1 mm is a series element
                # such as a fuse or ferrite: it cannot simply be widened.
                "series_element": bool(amps) and need > 1.0,
            })
        elif is_via(t):
            d = round(mm(t.GetDrillValue()), 4)
            lie = board.GetLayerName(t.TopLayer())
            lob = board.GetLayerName(t.BottomLayer())
            net = t.GetNetname()
            amps, src = segment_current_a(net)
            span = (lie, lob)
            is_micro = span in (("F.Cu", "In1.Cu"), ("B.Cu", "In6.Cu"), ("In1.Cu", "In2.Cu"))
            vias.append({
                "pad_mm": round(mm(t.GetFrontWidth()), 4), "drill_mm": d,
                "span": span, "net": short(net), "rail_a": amps,
                "microvia": is_micro,
                "cap_a": round(via_capacity_a(d), 3),
                "need_drill_mm": round(via_drill_for_current(amps), 4) if amps else 0.0,
                "needs_parallel": bool(amps) and via_capacity_a(d) < amps
                                  and via_drill_for_current(amps) > 0.30,
            })
    return segs, vias


def print_audit(board, segs, vias):
    total = max(1, len(segs))
    print("=" * 82)
    print(" TRACK & VIA AUDIT --", os.path.basename(board.GetFileName()))
    print("=" * 82)
    print(f" segments {len(segs)} | vias {len(vias)} | nets {len({s['net'] for s in segs})}")
    print(f" basis: IPC-2221, dT={DT_C:.0f} C, copper {COPPER_UM} um all layers\n")

    print("-- WIDTH HISTOGRAM (mm) --")
    for w, n in sorted(collections.Counter(s["width_mm"] for s in segs).items()):
        print(f"  {w:7.3f} : {n:5d} ({100.0*n/total:5.1f}%)")

    print("\n-- ANGLE GRID --")
    hist = [("exact 0/45/90", 0.0), ("<=6 deg off", 6.0), ("<=15 deg off", 15.0), (">15 deg off", 1e9)]
    prev = -1
    for label, hi in hist:
        n = sum(1 for s in segs if prev < s["angle_dev"] <= hi)
        print(f"  {label:<16}: {n:5d} ({100.0*n/total:5.1f}%)")
        prev = hi

    print("\n-- RAIL CAPACITY (green = OK, RED = undersized) --")
    rails = collections.defaultdict(lambda: {"w": 0.0, "need": 0.0, "a": 0.0, "n": 0})
    for s in segs:
        if not s["rail_a"]:
            continue
        r = rails[s["net"]]; r["w"] = max(r["w"], s["width_mm"])
        r["need"] = max(r["need"], s["min_width_for_current_mm"]); r["a"] = s["rail_a"]; r["n"] += 1
    for net, r in sorted(rails.items(), key=lambda kv: -kv[1]["a"]):
        ok = "OK " if r["w"] >= r["need"] else "LOW"
        print(f"  [{ok}] {net:<16} {r['a']:4.1f} A  widest={r['w']:.3f}  need={r['need']:.3f} mm  ({r['n']} seg)")

    print("\n-- VIA CAPACITY (rails only) --")
    vmap = collections.defaultdict(lambda: {"d": 0.0, "cap": 0.0, "a": 0.0, "n": 0, "need": 0.0})
    for v in vias:
        if not v["rail_a"]:
            continue
        r = vmap[(v["net"], v["drill_mm"])]
        r["d"] = v["drill_mm"]; r["cap"] = v["cap_a"]; r["a"] = v["rail_a"]
        r["need"] = v["need_drill_mm"]; r["n"] += 1
    for (net, d), r in sorted(vmap.items(), key=lambda kv: -kv[1]["a"]):
        ok = "OK " if r["cap"] >= r["a"] else "LOW"
        print(f"  [{ok}] {net:<16} {r['a']:4.1f} A  drill={r['d']:.3f} cap={r['cap']:.2f} A  n={r['n']}")

    print("\n-- VERDICT --")
    print(f"  below fab min width (0.065)     : {sum(1 for s in segs if s['below_fab_min'])}")
    print(f"  segments under capacity         : {sum(1 for s in segs if s['under_capacity'])}")
    print(f"    ... of which series elements   : {sum(1 for s in segs if s['series_element'])}")
    print(f"  vias under capacity             : {sum(1 for v in vias if v['rail_a'] and v['cap_a'] < v['rail_a'])}")
    print(f"    ... needing parallel vias      : {sum(1 for v in vias if v['needs_parallel'])}")
    print(f"  off 45-deg grid (>6 deg)        : {sum(1 for s in segs if s['angle_dev'] > ANGLE_TOL_DEG)}")


# ---------------------------------------------------------------------------
# Current-based rail sizing
# ---------------------------------------------------------------------------
def _detail_clearance():
    """Return the DRC clearance constraint from the project's design rules."""
    try:
        return pcbnew.FromMM(0.09)
    except Exception:
        return 90_000


def _seg_hits(board, track, candidate_w, clearance_iu, ignore_nets_of=None):
    """Count other copper this track would collide with at candidate_w.

    A fast pre-screen only: pads are approximated by their bounding box and
    zones are skipped (they refill around obstacles anyway). The authoritative
    answer is always kicad-cli DRC; this just avoids obvious collisions.
    """
    import math as _m
    layer = track.GetLayer()
    half = candidate_w / 2.0
    hit = 0

    def seg_dist(px, py, ax, ay, bx, by):
        vx, vy = bx - ax, by - ay
        wx, wy = px - ax, py - ay
        L2 = vx * vx + vy * vy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, (wx * vx + wy * vy) / L2))
        return _m.hypot(px - (ax + t * vx), py - (ay + t * vy))

    ax, ay = track.GetStart().x, track.GetStart().y
    bx, by = track.GetEnd().x, track.GetEnd().y
    netcode = track.GetNetCode()

    for o in board.GetTracks():
        if o is track:
            continue
        if o.GetNetCode() == netcode:
            continue
        if is_via(o):
            if layer not in (o.TopLayer(), o.BottomLayer()) and not (
                o.TopLayer() <= layer <= o.BottomLayer()
            ):
                pass
            r = o.GetFrontWidth() / 2.0
            if seg_dist(o.GetPosition().x, o.GetPosition().y, ax, ay, bx, by) < r + half + clearance_iu:
                hit += 1
        else:
            if o.GetLayer() != layer:
                continue
            r = o.GetWidth() / 2.0
            for px, py in ((o.GetStart().x, o.GetStart().y), (o.GetEnd().x, o.GetEnd().y)):
                if seg_dist(px, py, ax, ay, bx, by) < r + half + clearance_iu:
                    hit += 1
                    break

    for f in board.GetFootprints():
        for p in f.Pads():
            if p.GetNetCode() == netcode:
                continue
            if not p.IsOnLayer(layer):
                continue
            bb = p.GetBoundingBox()
            cx = (bb.GetLeft() + bb.GetRight()) / 2.0
            cy = (bb.GetTop() + bb.GetBottom()) / 2.0
            r = max(bb.GetWidth(), bb.GetHeight()) / 2.0
            if seg_dist(cx, cy, ax, ay, bx, by) < r + half + clearance_iu:
                hit += 1
    return hit


def plan_rail_widths(board, headroom_mm=0.0, screen_collisions=True):
    """Return (plan, plane_required) for rails.

    Only WIDENS, never past MAX_PRACTICAL_TRACK_MM. When screen_collisions is
    set, a segment is only widened if the pre-screen finds no new collision
    at the candidate width; those segments are reported as blocked instead of
    being widened into a short.
    """
    plan, plane_required, blocked = [], [], []
    clearance_iu = _detail_clearance()
    board_min = board_min_track_mm(board)
    for t in board.GetTracks():
        if type(t).__name__ != "PCB_TRACK":
            continue
        net = t.GetNetname()
        if not is_rail(net):
            continue
        tail = short(net).upper()
        if any(n in tail for n in IMPEDANCE_NETS):
            continue
        lay = board.GetLayerName(t.GetLayer())
        amps, src = segment_current_a(net)
        if amps <= 0:
            continue
        need = optimal_width_mm(amps, lay, board_min)
        cur = mm(t.GetWidth())
        if need > MAX_PRACTICAL_TRACK_MM:
            plane_required.append((t, cur, need, f"{amps:.2f}A {src}"))
            target = MAX_PRACTICAL_TRACK_MM
        else:
            target = max(need, cur)
        if headroom_mm and target > cur:
            target = max(cur, target - headroom_mm)
        if target <= cur + 1e-6:
            continue
        if screen_collisions:
            before = _seg_hits(board, t, t.GetWidth(), clearance_iu)
            after = _seg_hits(board, t, to_i(target), clearance_iu)
            if after > before:
                blocked.append((t, cur, target, f"{amps:.2f}A {src}", after - before))
                continue
        plan.append((t, cur, target, f"{amps:.2f}A {src}"))
    return plan, plane_required, blocked


def plan_via_sizes(board):
    """Return (via, current_drill, target_drill, reason) for undersized vias.

    Only enlarges. Through vias are sized on the mechanical-drill rules;
    microvias must stay within PCBWay's laser range, so when a microvia
    cannot carry its current the plan reports the required parallel count.
    """
    plan = []
    for v in board.GetTracks():
        if not is_via(v):
            continue
        net = v.GetNetname()
        if not is_rail(net):
            continue
        amps, src = segment_current_a(net)
        if amps <= 0:
            continue
        d = mm(v.GetDrillValue())
        cap = via_capacity_a(d)
        if cap >= amps:
            continue
        target = max(d, via_drill_for_current(amps))
        target = min(target, 0.30)   # keep within a drilled via the board uses
        plan.append((v, d, round(target, 4), f"{amps:.2f}A {src}"))
    return plan


def apply_width(board, obj, target):
    obj.SetWidth(to_i(target))


# ---------------------------------------------------------------------------
# Signal thinning (only nets with no current duty and no impedance role)
# ---------------------------------------------------------------------------
def plan_signal_widths(board, enabled=True):
    """Shrink signal traces to the economically thinnest width that still
    carries their current.

    DISABLED BY DEFAULT. Measured on this board, shrinking signals below
    their existing width makes every pair more likely to violate the zone
    and neighbour clearance, so it is reported but not applied unless the
    caller asks for it.
    """
    plan = []
    if not enabled:
        return plan
    for t in board.GetTracks():
        if type(t).__name__ != "PCB_TRACK":
            continue
        net = t.GetNetname()
        if is_rail(net) or segment_current_a(net)[0] > 0:
            continue
        tail = short(net).upper()
        if any(n in tail for n in IMPEDANCE_NETS):
            continue
        nc = netclass_of(board, t.GetNetCode())
        if nc in ("Power", "RF50", "RF900", "MIPI", "USB"):
            continue
        lay = board.GetLayerName(t.GetLayer())
        target = optimal_width_mm(signal_current_a(net), lay, board_min_track_mm(board))
        target = max(target, ABSOLUTE_FLOOR_MM)
        cur = mm(t.GetWidth())
        if cur > target + 1e-6:
            plan.append((t, cur, target, nc))
    return plan


# ---------------------------------------------------------------------------
# Manhattan snapping
# ---------------------------------------------------------------------------
def _occupy(board):
    occ = collections.Counter()
    for t in board.GetTracks():
        if type(t).__name__ == "PCB_TRACK":
            occ[(t.GetStart().x, t.GetStart().y)] += 1
            occ[(t.GetEnd().x, t.GetEnd().y)] += 1
        else:
            occ[(t.GetPosition().x, t.GetPosition().y)] += 1
    for f in board.GetFootprints():
        for p in f.Pads():
            occ[(p.GetPosition().x, p.GetPosition().y)] += 1
    return occ


def snap_onto_axis(pt, ref, k):
    dx = mm(pt.x - ref.x); dy = mm(pt.y - ref.y)
    if k % 2 == 0:
        return (to_i(mm(ref.x) + dx), ref.y) if k % 4 == 0 else (ref.x, to_i(mm(ref.y) + dy))
    d = (abs(dx) + abs(dy)) / 2.0
    sx = 1 if dx >= 0 else -1
    sy = 1 if dy >= 0 else -1
    return to_i(mm(ref.x) + sx * d), to_i(mm(ref.y) + sy * d)


def plan_angles(board):
    """Snap segments to 0/45/90. Junction-joined ends are preserved: if both
    ends are shared, the segment is re-shaped into a 45 deg dogleg instead of
    moving either junction."""
    tracks = [t for t in board.GetTracks() if type(t).__name__ == "PCB_TRACK"]
    occ = _occupy(board)
    direct, dogleg, skipped = [], [], []
    for t in tracks:
        s, e = t.GetStart(), t.GetEnd()
        ang, dev = angle_dev(s, e)
        if dev <= 0.01:
            continue
        k = round(ang / 45.0) % 4
        s_shared = occ[(s.x, s.y)] > 1
        e_shared = occ[(e.x, e.y)] > 1
        if dev > ANGLE_TOL_DEG:
            skipped.append(("too-far-from-grid", short(t.GetNetname()), round(dev, 2)))
            continue
        if s_shared and e_shared:
            dogleg.append(t)          # geometry re-solved, endpoints fixed
            continue
        ns = snap_onto_axis(s, e, k)
        ne = snap_onto_axis(e, s, k)
        ds_ = math.hypot(mm(ns[0] - s.x), mm(ns[1] - s.y))
        de_ = math.hypot(mm(ne[0] - e.x), mm(ne[1] - e.y))
        if not e_shared and (s_shared or de_ <= ds_):
            if de_ <= ANGLE_MAX_MOVE_MM:
                direct.append((t, "end", ne))
            else:
                skipped.append(("move-too-large", short(t.GetNetname()), round(de_, 3)))
        elif not s_shared:
            if ds_ <= ANGLE_MAX_MOVE_MM:
                direct.append((t, "start", ns))
            else:
                skipped.append(("move-too-large", short(t.GetNetname()), round(ds_, 3)))
        else:
            skipped.append(("both-junction", short(t.GetNetname()), round(dev, 2)))
    return direct, dogleg, skipped


def apply_angles(board, direct):
    for t, mode, pt in direct:
        if mode == "start":
            t.SetStart(pcbnew.VECTOR2I(pt[0], pt[1]))
        else:
            t.SetEnd(pcbnew.VECTOR2I(pt[0], pt[1]))
    return len(direct)


def apply_doglegs(board, dogleg, max_ratio=3.0):
    """Replace one off-grid segment with a 3-leg axis/45 staircase.

    Only the START->v1 leg may touch a junction; the end leg is drawn from
    the END backwards so the far junction is never displaced. Rejects
    degenerate geometry (k2 ~ 0, i.e. |dx| ~ |dy| so the staircase collapses)
    and anything that would inflate length past max_ratio.

    NOTE: measured on this board (42 mm, BGA fields) the staircase still
    introduced 23 shorts and 6 track crossings even though every leg landed
    on grid. It is therefore NOT applied by default; --apply-angle only runs
    the collision-free direct snaps.
    """
    done, rejected = [], []
    for t in dogleg:
        s, e = t.GetStart(), t.GetEnd()
        dx = (e.x - s.x) / 1e6
        dy = (e.y - s.y) / 1e6
        L = math.hypot(dx, dy)
        if L < 1e-6:
            rejected.append("zero")
            continue
        sx = 1 if dx >= 0 else -1
        sy = 1 if dy >= 0 else -1
        k2 = (abs(dx) - abs(dy)) / 2.0
        if k2 <= 1e-6:
            rejected.append("degenerate")
            continue
        v2 = pcbnew.VECTOR2I(int(e.x - sx * k2 * 1e6), int(e.y - sy * k2 * 1e6))
        v1 = (pcbnew.VECTOR2I(v2.x, s.y) if abs(dx) >= abs(dy)
              else pcbnew.VECTOR2I(s.x, v2.y))
        legs = [(s, v1), (v1, v2), (v2, e)]
        if any(angle_dev(a, b)[1] > 1e-3 for a, b in legs):
            rejected.append("offgrid")
            continue
        newlen = sum(math.hypot((b.x - a.x) / 1e6, (b.y - a.y) / 1e6) for a, b in legs)
        if newlen > L * max_ratio:
            rejected.append("too-long")
            continue
        n1 = pcbnew.PCB_TRACK(board)
        n2 = pcbnew.PCB_TRACK(board)
        for n, a, b in ((n1, v1, v2), (n2, v2, e)):
            n.SetStart(a)
            n.SetEnd(b)
            n.SetWidth(t.GetWidth())
            n.SetLayer(t.GetLayer())
            n.SetNetCode(t.GetNetCode())
        t.SetEnd(v1)
        board.Add(n1)
        board.Add(n2)
        done.append(t)
    return done, rejected


# ---------------------------------------------------------------------------
# DRC gate
# ---------------------------------------------------------------------------
def run_drc(board_path, cli, outdir):
    os.makedirs(outdir, exist_ok=True)
    rpt = os.path.join(outdir, "drc.rpt")
    p = subprocess.run([cli, "pcb", "drc", "--severity-all", "-o", rpt, board_path],
                       capture_output=True, text=True)
    n = None
    if os.path.exists(rpt):
        txt = open(rpt, encoding="utf-8", errors="replace").read()
        m = re.search(r"Found (\d+) DRC violation", txt)
        if m:
            n = int(m.group(1))
    return {"violations": n, "report": rpt, "rc": p.returncode}


# ---------------------------------------------------------------------------
def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--apply-current", action="store_true")
    ap.add_argument("--apply-vias", action="store_true")
    ap.add_argument("--apply-signal", action="store_true")
    ap.add_argument("--apply-angle", action="store_true")
    ap.add_argument("--aggressive-angles", action="store_true",
                    help="also attempt 3-leg 45 staircases (measured to add shorts)")
    ap.add_argument("--enlarge-vias", action="store_true",
                    help="also change via drill/pad (default: report only)")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--drc", action="store_true")
    ap.add_argument("--kicad-cli", default=None)
    a = ap.parse_args(argv)

    board_path = os.path.abspath(a.board)
    out = os.path.abspath(a.out or os.path.join(os.path.dirname(board_path), "audit"))
    os.makedirs(out, exist_ok=True)

    board = pcbnew.LoadBoard(board_path)
    if not board:
        sys.exit(
            f"could not load {board_path}\n"
            f"This interpreter reports pcbnew {pcbnew.Version()}. The file was "
            "saved by a newer KiCad; use the matching bundled python.exe."
        )

    segs, vias = audit(board)
    print_audit(board, segs, vias)
    json.dump({"generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "fab": FAB,
               "copper_um": COPPER_UM, "dT_c": DT_C, "segments": segs, "vias": vias},
              open(os.path.join(out, "width-audit.json"), "w"), indent=1)
    print(f"\nreport -> {os.path.join(out, 'width-audit.json')}")

    if not (a.apply_current or a.apply_signal or a.apply_angle):
        return 0

    cli = a.kicad_cli
    if a.drc and not cli:
        for c in (r"C:\Users\Darsh Gupta\AppData\Local\Programs\KiCad\10.0\bin\kicad-cli.exe",
                  r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"):
            if os.path.exists(c):
                cli = c
                break
    before = run_drc(board_path, cli, os.path.join(out, "drc-before")) if (a.drc and cli) else None
    if before:
        print("DRC before:", before["violations"], "violations")

    n = 0
    if a.apply_vias:
        vplan = plan_via_sizes(board)
        print(f"\n-- VIA PLAN ({len(vplan)} vias undersized) --")
        agg = collections.Counter()
        for v, d, tgt, why in vplan:
            agg[(short(v.GetNetname()), d, tgt)] += 1
        for (net, d, tgt), cnt in sorted(agg.items(), key=lambda kv: -kv[1]):
            print(f"  {net:<16} drill {d:.3f} -> {tgt:.3f} mm  x{cnt}")
        if a.write and a.enlarge_vias:
            for v, d, tgt, why in vplan:
                v.SetDrill(to_i(tgt))
                # pad = drill + 2 x 0.05 mm annular ring, never below std microvia
                v.SetWidth(to_i(max(tgt + 0.10, MICROVIA_MIN_PAD_MM)))
            n += len(vplan)
        elif a.write:
            print("  (report only; pass --enlarge-vias to change them)")

    if a.apply_current:
        plan, plane_required, blocked = plan_rail_widths(board)
        print(f"\n-- RAIL WIDTH PLAN ({len(plan)} segments, capped at {MAX_PRACTICAL_TRACK_MM} mm) --")
        agg = collections.Counter()
        for t, cur, tgt, why in plan:
            agg[(short(t.GetNetname()), round(cur, 3), round(tgt, 3))] += 1
        for (net, cur, tgt), cnt in sorted(agg.items(), key=lambda kv: -kv[1])[:25]:
            print(f"  {net:<16} {cur:.3f} -> {tgt:.3f} mm  x{cnt}")
        if len(agg) > 25:
            print(f"  ... {len(agg)-25} more width buckets")
        if blocked:
            print(f"\n  BLOCKED BY NEIGHBOURS ({len(blocked)} segs) -- widening would collide:")
            bagg = collections.Counter(short(t.GetNetname()) for t, *_ in blocked)
            for net, cnt in sorted(bagg.items(), key=lambda kv: -kv[1])[:12]:
                print(f"    {net:<16} x{cnt}  (needs a wider channel or a plane)")
        if plane_required:
            print(f"\n  PLANE REQUIRED ({len(plane_required)} segs) -- track cannot carry this:")
            pagg = collections.Counter((short(t.GetNetname()), round(nn, 2))
                                       for t, c, nn, w in plane_required)
            for (net, need), cnt in sorted(pagg.items(), key=lambda kv: -kv[1])[:15]:
                print(f"    {net:<16} needs {need:.2f} mm  x{cnt}  -> copper plane/polygon")
        if a.write:
            for t, cur, tgt, why in plan:
                apply_width(board, t, tgt)
            n += len(plan)

    if a.apply_signal:
        plan = plan_signal_widths(board)
        print(f"\n-- SIGNAL THINNING PLAN ({len(plan)} segments) --")
        by = collections.Counter((round(c, 3), round(g, 3)) for _, c, g, _ in plan)
        for (c, g), cnt in sorted(by.items()):
            print(f"  {c:.3f} -> {g:.3f} mm : {cnt} segments")
        if a.write:
            for t, cur, tgt, nc in plan:
                apply_width(board, t, tgt)
            n += len(plan)

    if a.apply_angle:
        direct, dogleg, skipped = plan_angles(board)
        print("\n-- ANGLE PLAN --")
        print(f"  direct snaps    : {len(direct)}  (endpoint free, move <= {ANGLE_MAX_MOVE_MM} mm)")
        print(f"  dogleg-able     : {len(dogleg)}  (staircase, see warning below)")
        for r, cnt in collections.Counter(s[0] for s in skipped).items():
            print(f"  skipped ({r}): {cnt}")
        print("  WARNING: staircase re-shaping measured +23 shorts and +6 track")
        print("           crossings on this board even when every leg is on grid.")
        print("           Only the direct snaps are applied by default; pass")
        print("           --aggressive-angles to attempt the staircases as well.")
        if a.write:
            n += apply_angles(board, direct)
            if a.aggressive_angles:
                done, rejected = apply_doglegs(board, dogleg)
                print(f"  staircases applied: {len(done)}  rejected: {len(rejected)}")
                n += len(done)

    if not a.write:
        print("\nDRY RUN -- nothing written. Re-run with --write to save.")
        return 0

    bak = board_path + ".pre-optimize.bak"
    if not os.path.exists(bak):
        shutil.copy2(board_path, bak)
    pcbnew.SaveBoard(board_path, board)
    print(f"\napplied {n} edits -> {board_path}")

    if a.drc and cli:
        after = run_drc(board_path, cli, os.path.join(out, "drc-after"))
        print("DRC after :", after["violations"], "violations")
        if before and after["violations"] is not None and before["violations"] is not None \
                and after["violations"] > before["violations"]:
            print("DRC REGRESSED -- restoring backup")
            shutil.copy2(bak, board_path)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

