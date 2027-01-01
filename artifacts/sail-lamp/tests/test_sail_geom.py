import itertools
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sail_geom as g  # noqa: E402

# The design these tests describe. They read this copy, not the live
# spec.json, so a T1 result changes the lamp without turning them red.
BASE = Path(__file__).with_name("baseline_spec.json")


@pytest.fixture
def spec():
    return g.load_spec(BASE)


def test_live_spec_can_be_built():
    assert g.check(g.load_spec()) == []


def test_outline_lengths_match_the_design(spec):
    assert [round(r["reach"], 1) for r in g.rows(spec)] == [
        29.5, 49.0, 63.7, 75.7, 85.6, 93.8, 100.4, 105.5, 109.1, 111.3, 112.0]


def test_rows_sit_on_the_tier_pitch(spec):
    r = g.rows(spec)
    assert [x["v_bot"] for x in r] == [270 - 27 * k for k in range(11)]
    assert [x["stepped"] for x in r] == [False] + [True] * 10
    assert all(abs(x["len"] - (x["reach"] - 4.0)) < 1e-9 for x in r)


def test_pixels_per_tier(spec):
    assert g.pixels_per_tier(spec) == [2, 3, 4, 4, 5, 5, 5, 6, 6, 6]
    dense = g.load_spec(BASE, overrides={"pitch": 6.94})
    assert g.pixels_per_tier(dense) == [5, 8, 9, 11, 12, 13, 14, 14, 14, 14]


def test_sizes_fit_the_printer(spec):
    assert g.sail_h(spec) == 297.0
    assert g.frame_bbox(spec) == (230.0, 307.7, 13.5)
    assert g.hat_bbox(spec) == (238.0, 17.5, 302.0)
    assert g.check(spec) == []


def test_strip_seat_is_11_mm_with_the_lip_kept(spec):
    assert spec["step_w"] == 11.0                             # the owner's figure, 2026-12-30
    assert spec["frame_d"] - spec["step_w"] == 2.5            # the lip on the closed side
    assert (spec["hat_d"] - spec["frame_d"]) / 2 - spec["skin"] == pytest.approx(1.2)


def test_outline_lean(spec):
    assert 41.0 < g.lean_deg(spec, 20.0) < 41.6       # top of the lit sail
    assert 14.0 < g.y_45(spec) < 15.3                 # past 45 degrees only inside the headboard
    assert g.lean_deg(spec, 290.0) < 0.01             # upright at the foot


def test_hat_passes_over_the_frame(spec):
    assert g.tip_corner_clearance(spec) >= 1.2
    assert g.slide_clearance(spec) == pytest.approx(1.2)      # the face gap is the tightest
    tight = g.load_spec(BASE, overrides={"tip_gap": 2.0})
    assert g.tip_corner_clearance(tight) < 0.3
    assert any("tip" in m for m in g.check(tight))
    assert g.slide_clearance(g.load_spec(BASE, overrides=g.t1_overrides())) == pytest.approx(1.2)
    assert g.slide_clearance(g.load_spec(BASE, overrides={"skin": 1.0})) == pytest.approx(1.0)


def test_outline_points(spec):
    pts = g.outline_pts(spec)
    assert pts[0] == pytest.approx((7.0, 302.0))
    assert pts[-1] == pytest.approx((119.0, 12.0))
    assert all(a[0] < b[0] and a[1] > b[1] for a, b in zip(pts, pts[1:]))


def test_band_table(spec):
    t = g.band_table(spec)
    dark = [(a, b) for a, b, c in t if c == "dark"]
    assert dark == [(0.0, 12.0)] + [(32.0 + 27 * k, 39.0 + 27 * k) for k in range(9)] + [(275.0, 302.0)]
    assert all(b - a == 20.0 for a, b, c in t if c == "lit")
    tall = g.band_table(g.load_spec(BASE, overrides={"band_h": 9.0}))
    assert all(b - a == 18.0 for a, b, c in tall if c == "lit")


def test_band_table_refuses_a_height_between_layers(spec):
    with pytest.raises(ValueError, match="39"):
        g.band_table(spec, layer_h=0.16)
    assert g.band_table(spec, layer_h=0.1)


def test_rect_union_area():
    assert g.rect_union_area([(0, 0, 2, 2), (1, 1, 3, 3)]) == pytest.approx(7.0)
    assert g.rect_union_area([(0, 0, 1, 1), (1, 0, 2, 1)]) == pytest.approx(2.0)


def test_frame_rects_and_expectations(spec):
    fr = g.frame_rects(spec)
    assert len(fr["body"]) == 24          # mast, tenon, 22 arms and foot rails
    assert len(fr["cut"]) == 21           # channel and 20 strip steps
    e = g.expect(spec)
    assert e["frame_body_mm3"] == pytest.approx(g.rect_union_area(fr["body"]) * 13.5)
    assert e["frame_cut_mm3"] == pytest.approx(g.rect_union_area(fr["cut"]) * 11.0)
    assert 85_000 < e["hat_shell_mm3"] < 98_000       # the spec's 115 g at 1.27 g/cm3, near enough


def test_t1_overrides_make_the_test_piece():
    s = g.load_spec(BASE, overrides=g.t1_overrides())
    assert [r["i"] for r in g.rows(s)] == [9, 10, 11]
    assert g.frame_bbox(s) == (230.0, 70.2, 13.5)     # 7.7 tenon, 0.3 short of the boom's underside, + 54 + side B's 8.5 mm arm
    assert g.hat_bbox(s) == (238.0, 17.5, 68.0)
    assert g.check(s) == []


@pytest.mark.parametrize("pitch,step,skin,band", list(itertools.product(
    (16.67, 6.94), ((2.5, 7.0), (4.0, 8.5)), (0.6, 0.8, 1.0), (7.0, 9.0))))
def test_every_t1_outcome_is_buildable(pitch, step, skin, band):
    s = g.load_spec(BASE, overrides={"pitch": pitch, "step_d": step[0], "step_d_b": step[0],
                               "arm_h": step[1], "arm_h_b": step[1], "skin": skin, "band_h": band})
    assert g.check(s) == []


def test_check_names_what_is_wrong(spec):
    assert any("bed" in m for m in g.check(g.load_spec(BASE, overrides={"tier_pitch": 30.0})))
    assert any("channel" in m for m in g.check(g.load_spec(BASE, overrides={"chan_w": 12.0})))


def test_mast_keeps_its_walls_at_every_arm(spec):
    # The deep cut (channel and strip steps) must not cross the mast's side
    # walls: that left the mast hanging on its 2.5 mm back lip at each arm.
    fr = g.frame_rects(spec)
    wall_in, wall_out = spec["chan_w"] / 2, spec["mast_w"] / 2
    for u0, _v0, u1, _v1 in fr["cut"][1:]:
        assert min(abs(u0), abs(u1)) >= wall_out - 1e-9
    assert len(fr["notch"]) == 20                      # one wire notch per strip
    for u0, v0, u1, v1 in fr["notch"]:
        assert sorted((abs(u0), abs(u1))) == [wall_in, wall_out]
        assert v1 - v0 == pytest.approx(7.0)      # the arm's whole height: four wires cross here
    e = g.expect(spec)
    assert e["frame_notch_mm3"] == pytest.approx(20 * 3.0 * 7.0 * 4.0)
    stub = g.frame_rects(g.load_spec(BASE, overrides=g.t1_overrides()))["notch"]
    assert sorted(set(round(v1 - v0, 3) for _u0, v0, _u1, v1 in stub)) == [7.0, 8.5]   # side A, side B
    assert spec["frame_d"] - spec["notch_w"] >= 8.0    # wall left under each notch
    assert any("notch" in m for m in g.check(g.load_spec(BASE, overrides={"notch_w": 8.0})))


def test_every_strip_arm_has_a_wire_groove_back_to_the_mast(spec):
    fr, hm = g.frame_rects(spec), spec["mast_w"] / 2
    stepped = [r for r in g.rows(spec) if r["stepped"]]
    grooves = [r for r in fr["run"] if r[3] - r[1] == pytest.approx(2.0)]
    walls = [r for r in fr["run"] if r[3] - r[1] == pytest.approx(1.25)]
    assert len(grooves) == len(walls) == 20 and len(fr["run"]) == 40
    for u0, v0, u1, _v1 in grooves:
        row = next(r for r in stepped if v0 == pytest.approx(r["v_bot"] + 1.25))
        # from the mast's side, where the wire notch begins, to the tip
        assert sorted((abs(u0), abs(u1))) == pytest.approx([hm, hm + row["len"]])
    for u0, v0, u1, v1 in walls:
        row = next(r for r in stepped if v0 == pytest.approx(r["v_bot"] + 3.25))
        assert v1 == pytest.approx(row["v_bot"] + 4.5)             # up to the strip's seat
        assert abs(u1 - u0) == pytest.approx(5.0)
        assert max(abs(u0), abs(u1)) == pytest.approx(hm + row["len"])
    assert spec["run_d"] <= spec["notch_w"]                        # the groove opens into the notch
    want = 2.5 * sum(2 * (r["len"] * 2.0 + 5.0 * 1.25) for r in stepped)
    assert g.expect(spec)["frame_run_mm3"] == pytest.approx(want)
    assert want == pytest.approx(8973.27, abs=0.01)


def test_the_test_stub_carries_the_groove_on_both_sides():
    s = g.load_spec(BASE, overrides=g.t1_overrides())
    run = g.frame_rects(s)["run"]
    assert len(run) == 12                                          # three rows, two sides, groove and wall
    # side B's seat is 4 mm down in an 8.5 mm arm: the same 4.5 mm above the arm's bottom edge
    tops = sorted(set(round(v1 % 27.0, 3) for u0, _v0, _u1, v1 in run if u0 > 0))     # rows are 27 mm apart
    assert tops == [3.25, 4.5]
    assert g.check(s) == []


def test_a_groove_that_cannot_be_cut_is_refused():
    def said(**over):
        return g.check(g.load_spec(BASE, overrides=over))
    assert any("groove" in m and "side A" in m for m in said(arm_h=6.0))                  # 0.25 mm left under the seat
    assert any("groove" in m and "side B" in m for m in said(arm_h_b=7.5, step_d_b=4.0))  # the old test stub
    assert any("groove" in m and "side" in m for m in said(run_up=1.0, run_h=2.25))       # under 1.2 mm below it
    assert any("groove" in m and "notch" in m for m in said(run_d=4.5))
    assert any("groove" in m and "band" in m for m in said(band_h=3.0))
    assert any("crossing" in m for m in said(run_cross=50.0))                             # the shortest strip arm is 45 mm


def test_boom_stage_volumes_add_up(spec):
    # One figure per build stage, so a join or cut that does nothing is caught
    # where it happens and not as a small error in the total.
    e = g.expect(spec)
    block = spec["boom_l"] * spec["boom_w"] * spec["boom_h"]
    assert e["boom_ends_mm3"] == pytest.approx((4 - 3.141592653589793) * 6.5 ** 2 * 8.0)
    assert e["boom_slot_mm3"] == pytest.approx(30.4 * 13.9 * 8.0)
    assert e["boom_pilot_mm3"] == pytest.approx(2 * 3.141592653589793 * 1.3 ** 2 * 6.0)
    assert 3200.0 < e["boom_groove_mm3"] < 3600.0      # a 1.4 mm ring about 505 mm round, 5 mm deep
    assert e["boom_mm3"] == pytest.approx(block - e["boom_ends_mm3"] - e["boom_groove_mm3"]
                                          - e["boom_slot_mm3"] - e["boom_pilot_mm3"])


def test_mast_stops_below_the_hats_cap(spec):
    # The mast was as tall as the hat's outer top (v = 296), so the hat landed
    # on the mast's top edges about 1.5 mm before its skirt reached the groove.
    mast = g.frame_rects(spec)["body"][0]
    assert g.sail_h(spec) - mast[3] == pytest.approx(3.0)
    # at the mast's faces the cap's inside is 1.5 mm below its outside, in the edge round
    assert g.mast_top_clearance(spec) == pytest.approx(1.498, abs=0.005)
    thick = g.load_spec(BASE, overrides={"skin": 1.0})
    assert g.mast_top_clearance(thick) == pytest.approx(1.236, abs=0.005)
    assert g.check(thick) == []
    flush = g.load_spec(BASE, overrides={"top_gap": 0.0})
    assert g.mast_top_clearance(flush) < 0
    assert any("mast" in m and "cap" in m for m in g.check(flush))
    stub = g.load_spec(BASE, overrides=g.t1_overrides())
    assert g.mast_top_clearance(stub) == float("inf")      # the stub ends far below any cap


def test_arm_tips_are_measured_square_to_the_leaning_hat(spec):
    # The first formula stretched only the skin by the lean and measured along
    # the arm; where the hat leans 41 degrees that overstated the gap by 0.6 mm.
    assert g.tip_corner_clearance(spec) == pytest.approx(1.47, abs=0.02)
    assert g.tip_corner_clearance(g.load_spec(BASE, overrides={"skin": 1.0})) == pytest.approx(1.21, abs=0.02)
    old = g.load_spec(BASE, overrides={"tip_gap": 3.5, "skin": 1.0})
    assert g.tip_corner_clearance(old) == pytest.approx(0.84, abs=0.02)
    assert any("arm tip" in m for m in g.check(old))
