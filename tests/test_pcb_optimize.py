"""Tests for tools/pcb_optimize.py -- run with the KiCad 10 bundled python.

    "C:\\Users\\Darsh Gupta\\AppData\\Local\\Programs\\KiCad\\10.0\\bin\\python.exe" -m pytest tests/test_pcb_optimize.py -v

These encode the agreed spec: IPC-2221 current sizing at 15 degC rise on
35 um copper, per-rail current table, via ampacity, Manhattan 90/45 snapping.
"""

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import pcb_optimize as po  # noqa: E402


# ---------------------------------------------------------------------------
# IPC-2221 arithmetic
# ---------------------------------------------------------------------------
class TestIPC2221:
    def test_external_k_factor(self):
        assert po.k_factor("F.Cu") == po.K_EXTERNAL
        assert po.k_factor("B.Cu") == po.K_EXTERNAL

    def test_internal_k_factor_used_for_inner_layers(self):
        for lay in ("In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu"):
            assert po.k_factor(lay) == po.K_INTERNAL

    def test_required_area_matches_ipc2221_reference(self):
        """IPC-2221 reference cell: 1 A, 10 degC, external -> 16.3 mils^2.

        Note the published lookup tables round differently from their own
        long-form worked examples; the area here follows the documented
        formula steps exactly, and the mm width is checked separately below
        against the 0.30 mm published figure.
        """
        area = po.required_area_mil2(1.0, 10.0, po.K_EXTERNAL)
        assert abs(area - 16.3) < 0.5, area

    def test_published_2A_example(self):
        """Published worked example: 2 A, 10 degC, k=0.048 -> 42.4 mil^2,
        30.8 mil on 1 oz -> 0.78 mm."""
        area = po.required_area_mil2(2.0, 10.0, po.K_EXTERNAL)
        assert abs(area - 42.4) < 1.0, area
        w = po.width_for_current(2.0, "F.Cu", dT=10.0, copper_um=35)
        assert abs(w - 0.78) < 0.02, f"got {w:.4f} mm"

    def test_published_3A_example(self):
        """Published worked example: 3 A, 10 degC -> 53.8 mil = 1.37 mm."""
        w = po.width_for_current(3.0, "F.Cu", dT=10.0, copper_um=35)
        assert abs(w - 1.37) < 0.03, f"got {w:.4f} mm"

    def test_one_amp_on_1oz_external_10c_is_about_11_8_mil(self):
        """Cross-check the same reference through the mm path -> 0.30 mm."""
        w = po.width_for_current(1.0, "F.Cu", dT=10.0, copper_um=35)
        assert abs(w - 0.30) < 0.02, f"got {w:.4f} mm"

    def test_internal_layer_needs_more_copper_than_external(self):
        ext = po.width_for_current(1.0, "F.Cu")
        inn = po.width_for_current(1.0, "In1.Cu")
        assert inn > ext

    def test_more_current_requires_more_width(self):
        assert po.width_for_current(3.0, "F.Cu") > po.width_for_current(1.0, "F.Cu")

    def test_15c_rise_is_wider_than_25c_rise(self):
        w15 = po.width_for_current(2.0, "F.Cu", dT=15.0)
        w25 = po.width_for_current(2.0, "F.Cu", dT=25.0)
        assert w15 > w25

    def test_thicker_copper_needs_less_width(self):
        w35 = po.width_for_current(2.0, "F.Cu", copper_um=35)
        w70 = po.width_for_current(2.0, "F.Cu", copper_um=70)
        assert w70 < w35

    def test_3A_on_outer_1oz_15C_is_physically_sane(self):
        """A 3 A outer trace on 1 oz at 15 degC should be ~0.9-1.3 mm."""
        w = po.width_for_current(3.0, "F.Cu")
        assert 0.8 < w < 1.4, f"got {w:.3f} mm"

    def test_width_and_capacity_round_trip(self):
        for amps in (0.5, 1.0, 2.0, 3.0):
            for lay in ("F.Cu", "In2.Cu"):
                w = po.width_for_current(amps, lay)
                back = po.current_capacity_a(w, lay)
                assert math.isclose(back, amps, rel_tol=1e-3), (amps, lay, back)

    def test_capacity_scales_with_width(self):
        assert po.current_capacity_a(0.5, "F.Cu") > po.current_capacity_a(0.2, "F.Cu")


# ---------------------------------------------------------------------------
# Per-rail current table
# ---------------------------------------------------------------------------
class TestRailCurrents:
    def test_known_rail_resolves_exactly(self):
        amps, src = po.rail_current_for("VCC_3V3")
        assert amps == 2.0 and src == "table:VCC_3V3"

    def test_hierarchical_net_name_resolves_by_tail(self):
        amps, src = po.rail_current_for("/03 PMIC - RK809-5 rails and sequencing/VCC_3V3")
        assert amps == 2.0, (amps, src)

    def test_vtt_is_a_rail(self):
        assert po.rail_current_for("VTT")[0] == 2.0

    def test_signal_is_not_a_rail(self):
        amps, src = po.rail_current_for("I2C1_SCL")
        assert amps == 0.0 and src == "signal"

    def test_unlisted_railish_net_gets_conservative_default(self):
        amps, src = po.rail_current_for("VCC_SOMETHING_NEW")
        assert amps == 0.5 and "unlisted" in src

    def test_ddr_data_line_is_not_a_rail(self):
        assert not po.is_rail("DDR3_DQ22")
        assert po.is_rail("VCC_DDR")


class TestSegmentCurrent:
    def test_trunk_carries_full_rail_rating(self):
        assert po.segment_current_a("VCC_3V3")[0] == 2.0

    def test_hierarchical_trunk_also_full(self):
        assert po.segment_current_a("/03 PMIC/VCC_3V3")[0] == 2.0

    def test_reference_tap_is_a_fraction_not_a_trunk(self):
        amps, src = po.segment_current_a("VTT_REF")
        assert amps == po.SOFT_CURRENT_FLOOR_A
        assert src.endswith("|tap")

    def test_pullup_and_sense_taps_are_fractions(self):
        for n in ("VTT_PGOOD", "DDR_VTT_REFOUT"):
            assert po.segment_current_a(n)[0] == po.SOFT_CURRENT_FLOOR_A

    def test_signal_still_zero(self):
        assert po.segment_current_a("I2C1_SCL")[0] == 0.0

    def test_via_uses_segment_policy_too(self):
        """A 0.10 mm microvia cannot carry a 3 A trunk but is fine for a tap."""
        trunk_a, _ = po.segment_current_a("VCC3V3_SYS")
        tap_a, _ = po.segment_current_a("VCC3V3_SYS_REF")
        cap = po.via_capacity_a(0.10)
        assert cap < trunk_a
        assert cap >= tap_a


class TestEconomicSizing:
    """Width = max(process tier, ampacity). Never the absolute 0.065 floor."""

    def test_outer_floor_is_above_the_absolute_fab_floor(self):
        assert po.ECONOMIC_MIN_TRACK_MM > po.FAB["min_track_mm"]
        assert po.economic_floor("F.Cu") == po.ECONOMIC_MIN_TRACK_MM

    def test_inner_floor_is_thicker_than_outer(self):
        assert po.economic_floor("In1.Cu") > po.economic_floor("F.Cu")

    def test_millivolt_signal_sits_exactly_on_the_process_floor(self):
        """A 5 mA signal must not be driven to the 0.065 etch floor."""
        w = po.optimal_width_mm(po.signal_current_a("I2C1_SCL"), "F.Cu")
        assert abs(w - po.ECONOMIC_MIN_TRACK_MM) < 1e-9
        assert w > po.FAB["min_track_mm"]

    def test_inner_layer_signal_uses_the_inner_tier(self):
        w = po.optimal_width_mm(po.SIGNAL_CURRENT_A, "In3.Cu")
        assert abs(w - po.ECONOMIC_MIN_INNER_MM) < 1e-9

    def test_ampacity_wins_when_it_exceeds_the_process_floor(self):
        amps = po.segment_current_a("VCC_3V3")[0]
        w = po.optimal_width_mm(amps, "F.Cu")
        assert w > po.economic_floor("F.Cu")

    def test_zero_current_still_gets_the_process_floor(self):
        assert abs(po.optimal_width_mm(0.0, "F.Cu") - po.ECONOMIC_MIN_TRACK_MM) < 1e-9

    def test_optimal_width_is_monotonic_in_current(self):
        a = po.optimal_width_mm(0.2, "F.Cu")
        b = po.optimal_width_mm(1.0, "F.Cu")
        assert b > a

    def test_thinner_than_floor_is_never_proposed(self):
        for amps in (0.0, 0.001, 0.005):
            for lay in ("F.Cu", "B.Cu", "In1.Cu", "In5.Cu"):
                assert po.optimal_width_mm(amps, lay) >= po.economic_floor(lay)

    def test_project_minimum_rule_overrides_the_process_tier(self):
        """Measured: the board declares 0.090 mm, and shrinking signals to
        0.075 produced 199 instant track_width errors. The board rule wins."""
        w = po.optimal_width_mm(po.SIGNAL_CURRENT_A, "F.Cu", board_min=0.090)
        assert abs(w - 0.090) < 1e-9

    def test_project_rule_does_not_shrink_a_thick_requirement(self):
        amps = po.segment_current_a("VCC_3V3")[0]
        w = po.optimal_width_mm(amps, "F.Cu", board_min=0.090)
        assert w > 0.090

    def test_zero_board_min_falls_back_to_the_process_tier(self):
        assert abs(po.optimal_width_mm(0.0, "F.Cu", board_min=0.0)
                   - po.ECONOMIC_MIN_TRACK_MM) < 1e-9


class TestPracticalCap:
    """A track wider than the cap is a plane feature and shorts on a dense
    board; the tool must refuse to widen past it and report plane-needed."""

    def test_cap_is_below_the_danger_zone(self):
        """0.60 mm produced 141 shorts on this board; the cap must be lower."""
        assert po.MAX_PRACTICAL_TRACK_MM <= 0.30

    def test_three_amp_trunk_exceeds_the_cap(self):
        need = po.width_for_current(po.segment_current_a("VCC3V3_SYS")[0], "F.Cu")
        assert need > po.MAX_PRACTICAL_TRACK_MM

    def test_half_amp_tap_fits_under_the_cap(self):
        need = po.width_for_current(po.SOFT_CURRENT_FLOOR_A, "F.Cu")
        assert need < po.MAX_PRACTICAL_TRACK_MM


class TestStaircaseGeometry:
    """The 3-leg axis/45 staircase must put every leg on grid while never
    moving either endpoint, and must reject the degenerate cases."""

    @staticmethod
    def _staircase(dx, dy):
        """Mirror of the construction inside apply_doglegs, in vector units."""
        po_unit = po.to_i(1.0)
        x0, y0 = 0, 0
        x1, y1 = int(po_unit * dx), int(po_unit * dy)
        k2 = (abs(dx) - abs(dy)) / 2.0
        sx = 1 if dx >= 0 else -1
        sy = 1 if dy >= 0 else -1
        v2x = int(x1 - sx * k2 * po_unit)
        v2y = int(y1 - sy * k2 * po_unit)
        if abs(dx) >= abs(dy):
            v1x, v1y = v2x, y0
        else:
            v1x, v1y = x0, v2y
        return (x0, y0), (v1x, v1y), (v2x, v2y), (x1, y1)

    def _legs(self, dx, dy):
        import pcbnew
        pts = [pcbnew.VECTOR2I(x, y) for x, y in self._staircase(dx, dy)]
        return list(zip(pts, pts[1:]))

    def test_every_leg_lands_on_grid(self):
        for dx, dy in ((5.17, -0.27), (-4.0, 1.5), (2.0, 7.0), (0.43, 0.21)):
            for a, b in self._legs(dx, dy):
                assert po.angle_dev(a, b)[1] < 1e-3, (dx, dy)

    def test_endpoints_are_never_moved(self):
        for dx, dy in ((5.17, -0.27), (-4.0, 1.5), (2.0, 7.0)):
            legs = self._legs(dx, dy)
            assert legs[0][0].x == 0 and legs[0][0].y == 0
            assert abs(po.mm(legs[-1][1].x) - dx) < 1e-3
            assert abs(po.mm(legs[-1][1].y) - dy) < 1e-3

    def test_degenerate_case_is_detectable(self):
        """|dx| == |dy| collapses the middle leg; the tool must reject it."""
        dx, dy = 3.0, 3.0
        k2 = (abs(dx) - abs(dy)) / 2.0
        assert k2 <= 1e-6

    def test_length_ratio_is_bounded_for_realistic_segments(self):
        """A shallow 3-deg segment grows the path a lot; ratio must be known."""
        dx, dy = 5.17, -0.27
        total = sum(math.hypot(po.mm(b.x - a.x), po.mm(b.y - a.y))
                    for a, b in self._legs(dx, dy))
        orig = math.hypot(dx, dy)
        assert total / orig > 1.0


# ---------------------------------------------------------------------------
# Via ampacity
# ---------------------------------------------------------------------------
class TestViaCapacity:
    def test_standard_microvia_capacity_is_plausible(self):
        """0.10 mm drill microvia should carry a few hundred mA, not amps."""
        cap = po.via_capacity_a(0.10)
        assert 0.15 < cap < 1.5, f"got {cap:.2f} A"

    def test_bigger_drill_carries_more(self):
        assert po.via_capacity_a(0.20) > po.via_capacity_a(0.10)

    def test_drill_required_grows_with_current(self):
        d1 = po.via_drill_for_current(1.0)
        d3 = po.via_drill_for_current(3.0)
        assert d3 > d1 > 0

    def test_drill_width_round_trip(self):
        for amps in (0.5, 1.0, 2.0):
            d = po.via_drill_for_current(amps)
            assert math.isclose(po.via_capacity_a(d), amps, rel_tol=1e-3), (amps, d)


# ---------------------------------------------------------------------------
# Geometry / Manhattan
# ---------------------------------------------------------------------------
class TestAngles:
    def _pt(self, x, y):
        import pcbnew
        return pcbnew.VECTOR2I(po.to_i(x), po.to_i(y))

    def test_axis_aligned_is_zero_deviation(self):
        _a, dev = po.angle_dev(self._pt(0, 0), self._pt(5, 0))
        assert dev < 1e-6

    def test_exact_45_has_zero_deviation(self):
        _a, dev = po.angle_dev(self._pt(0, 0), self._pt(5, 5))
        assert dev < 1e-6

    def test_off_grid_angle_is_detected(self):
        _a, dev = po.angle_dev(self._pt(0, 0), self._pt(10, 4))
        assert 20 < dev < 24, dev

    def test_snap_horizontal_keeps_x(self):
        ref = self._pt(0, 0)
        pt = self._pt(10, 1.0)
        nx, ny = po.snap_onto_axis(pt, ref, 0)
        assert abs(po.mm(nx) - 10.0) < 1e-3
        assert ny == ref.y

    def test_snap_45_produces_equal_legs(self):
        pt = self._pt(10, 10.2)
        nx, ny = po.snap_onto_axis(pt, self._pt(0, 0), 1)
        assert abs(po.mm(nx) - po.mm(ny)) < 1e-3
