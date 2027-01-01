import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hull_geom as h  # noqa: E402

# The same frozen copy of the spec that the sail's tests read.
BASE = Path(__file__).with_name("baseline_spec.json")


@pytest.fixture
def spec():
    return h.load_spec(BASE)


def test_live_spec_can_be_built():
    assert h.check(h.load_spec()) == []


def test_lines_are_the_design_pages(spec):
    assert h.deck_half(spec, 8) == pytest.approx(25.12, abs=0.01)      # transom half width
    assert h.deck_half(spec, 130) == pytest.approx(40.0)               # widest, 55 % aft of the bow
    assert h.deck_half(spec, 290) == pytest.approx(0.0, abs=1e-9)


def test_top_of_the_hull_is_flat(spec):
    # a rim that rose towards the ends would print as a run of shallow steps
    side = h.profile(spec)
    assert max(z for _, z in side) == 46.0
    top = [(x, z) for x, z in side if z > spec["wl"]]
    # one straight edge from the bow to the transom, so Fusion makes it a plane
    assert top == [(pytest.approx(283.55, abs=0.01), 46.0), (8.0, 46.0)]
    assert not any(k.startswith("sheer") for k in spec)


def test_stem_keeps_its_drawn_slope_and_is_cut_off_at_the_top(spec):
    # the page drew it to a point at (290, 53); the flat top meets it 7 mm lower
    (x0, z0), (x1, z1) = h.profile(spec)[4:6]
    assert (x0, z0) == (pytest.approx(254.98, abs=0.01), 15.0)
    assert (z1 - z0) / (x1 - x0) == pytest.approx((53.0 - 15.0) / (290.0 - 254.978))
    # so the bow ends in a flat as wide as the deck outline is there
    assert 2 * h.y_on(h.outline_at(spec, 46.0, n=2000), x1) == pytest.approx(8.7, abs=0.1)


def test_profile_is_the_drawn_side_view(spec):
    p = h.profile(spec)
    for corner in ((0.0, 15.0), (15.0, 0.0), (240.08, 0.0), (246.01, 6.0), (254.98, 15.0), (283.55, 46.0)):
        assert any(abs(x - corner[0]) < 0.01 and abs(z - corner[1]) < 0.01 for x, z in p)
    assert min(x for x, _ in p) == 0.0 and max(x for x, _ in p) == pytest.approx(283.55, abs=0.01)


def test_ends_rise_at_45_degrees_or_steeper(spec):
    assert h.check(spec) == []
    assert any("45" in m for m in h.check(dict(spec, hull_par=180.0)))   # a longer, shallower bow


def test_sides_lean_in_towards_the_bottom(spec):
    top, low = h.outline_at(spec, 46.0), h.outline_at(spec, 0.0)
    assert max(y for _, y in top) == pytest.approx(40.0, abs=0.02)
    assert max(y for _, y in low) == pytest.approx(40.0 - 46 * math.tan(math.radians(5.6)), abs=0.05)


def test_outline_runs_from_the_stern_to_the_centreline(spec):
    for z, inset in ((0.0, 0.0), (42.0, 2.0), (46.0, 0.0)):
        o = h.outline_at(spec, z, inset)
        assert o[0][0] == pytest.approx(0.0, abs=1e-6) and o[-1][1] == pytest.approx(0.0, abs=1e-6)
        assert all(a[0] < b[0] for a, b in zip(o, o[1:]))


def test_lid_drops_into_the_cavity(spec):
    lid, cav42 = h.lid_outline(spec), h.outline_at(spec, 42.0, inset=2.0)
    assert max(y for _, y in cav42) - max(y for _, y in lid) == pytest.approx(0.1, abs=0.01)
    assert max(y for _, y in h.outline_at(spec, 46.0, inset=2.0)) > max(y for _, y in cav42)


def test_lid_edge_leans_with_the_side_a_tenth_of_a_mm_from_it(spec):
    # the owner's decision, 2027-01-01: the deck's edge has the hull's angle
    # and stands 0.1 mm from it, at every height
    assert spec["lid_fit"] == 0.1
    widest = []
    for up, z in ((0.0, 42.0), (2.0, 44.0), (4.0, 46.0)):
        lid, near = h.lid_outline(spec, up), h.outline_at(spec, z, inset=2.1, n=2000)
        for x in (42.0, 145.0, 209.0, 260.0):
            assert h.y_on(lid, x) == pytest.approx(h.y_on(near, x), abs=0.005)
        cavity = h.outline_at(spec, z, inset=2.0, n=2000)
        widest.append(max(y for _, y in lid))
        assert max(y for _, y in cavity) - widest[-1] == pytest.approx(0.1, abs=0.005)
    assert widest[2] - widest[0] == pytest.approx(4 * math.tan(math.radians(5.6)), abs=0.002)
    # with no height given it is the underside, the narrowest section
    assert h.lid_outline(spec) == h.lid_outline(spec, 0.0)


def test_wire_hole_lies_under_the_mast_channel(spec):
    # across the sail the channel runs from the frame's open face to step_w in from it
    along, across = spec["wire_hole"]
    open_face = -spec["frame_d"] / 2
    assert along == spec["chan_w"]
    assert -across / 2 - spec["wire_off"] == pytest.approx(open_face)
    assert across / 2 - spec["wire_off"] == pytest.approx(open_face + spec["step_w"])


def test_lid_ends_clear_the_transom_and_stem_walls(spec):
    aft, low, top = h.lid_ends(spec)
    # aft: upright, 0.1 mm square off the 2 mm transom wall where it reaches
    # furthest forward, at the rim, so the lid can still drop straight in
    assert aft == pytest.approx(8 + 2.1 / math.cos(math.radians(h.transom_lean(spec))), abs=0.005)
    # forward: parallel to the stem, 0.1 mm square off its 2 mm wall
    run = (290 - 254.978) / (53 - 15)
    assert low == pytest.approx(279.86 - 2.1 * math.hypot(1, run), abs=0.01)
    assert top - low == pytest.approx(4 * run, abs=0.001)
    for up, fwd in ((0.0, low), (2.0, (low + top) / 2), (4.0, top)):
        xs = [x for x, _ in h.lid_outline(spec, up)]
        assert min(xs) == pytest.approx(aft, abs=1e-4) and max(xs) == pytest.approx(fwd, abs=1e-4)
    # the bow end overhangs no flatter than 45 degrees when the lid is printed underside down
    assert math.degrees(math.atan2(4, top - low)) >= 45


def test_lid_sketch_runs_past_both_ends(spec):
    # the underside outline, 1 mm past where the side view cuts each end
    aft, low, top = h.lid_ends(spec)
    drawn = h.lid_sketch_outline(spec)
    assert drawn[0][0] == pytest.approx(aft - 1, abs=1e-4) and drawn[-1][0] == pytest.approx(top + 1, abs=1e-4)
    assert min(y for _, y in drawn) > 1.0
    for x in (42.0, 145.0, 209.0):
        assert h.y_on(drawn, x) == pytest.approx(h.y_on(h.lid_outline(spec), x), abs=0.005)
    # the side view keeps what lies between the two ends, past the lid's faces
    keep = h.lid_side_view(spec)
    assert keep[0] == pytest.approx((aft, -1.0)) and keep[3] == pytest.approx((aft, 6.0))
    (x0, z0), (x1, z1) = keep[1], keep[2]
    assert (z0, z1) == (-1.0, 6.0) and (x1 - x0) / (z1 - z0) == pytest.approx((top - low) / 4)
    assert x0 + (x1 - x0) / 7 == pytest.approx(low)


def test_supply_fits_between_the_leaning_walls(spec):
    c = h.psu_clearance(spec)
    assert c["side"] >= 0.75 and c["top"] >= 5.0
    assert any("supply" in m for m in h.check(dict(spec, hull_wall=3.0)))


def test_turned_plinth_posts_and_holes_stay_on_the_lid(spec):
    assert h.check(spec) == []
    assert any("plinth" in m for m in h.check(dict(spec, yaw=25.0)))
    assert any("post" in m for m in h.check(dict(spec, post_x=[60.0, 224.0])))   # inside the supply bay


def test_holes_follow_the_turned_sail(spec):
    holes = h.lid_holes(spec)
    a = math.radians(12)
    assert holes["mast_bolt"] == pytest.approx((145 + 10 * math.cos(a), -10 * math.sin(a)))
    assert holes["wire"] == pytest.approx((145 - 1.25 * math.sin(a), -1.25 * math.cos(a)))
    assert holes["boom_bolts"][1] == pytest.approx((145 + 60 * math.cos(a), -60 * math.sin(a)))


def test_fits_the_bed(spec):
    assert h.expect(spec)["hull_bbox_mm"] == pytest.approx((283.55, 80.0, 46.0), abs=0.1)
    assert any("bed" in m for m in h.check(dict(spec, hull_l=310.0)))


def test_expected_volumes(spec):
    e = h.expect(spec)
    assert e["plinth_mm3"] == pytest.approx(176 * 22.5 * 6)
    # less than the box round it, more than half of it
    assert 0.5 * 290 * 80 * 46 < e["hull_outer_mm3"] < 290 * 80 * 46
    assert 0.5 * 267 * 75 * 4 < e["lid_mm3"] < 271 * 75 * 4
    # between a slab of its underside and a slab of its top
    low, top = (h._polygon_area(h._closed(h.lid_outline(spec, up))) * 4 for up in (0.0, 4.0))
    # the top is wider by the lean along both sides, and longer by the bow's slope
    assert low < e["lid_mm3"] < top and top - low == pytest.approx(2 * 4 * 0.392 * 270 + 4 * 3.69 * 9, rel=0.1)
    aft, _low, fwd = h.lid_ends(spec)
    assert e["deck_bbox_mm"][0] == pytest.approx(fwd - aft, abs=1e-3)
    assert e["deck_bbox_mm"][1] == pytest.approx(2 * max(y for _, y in h.lid_outline(spec, 4.0)), abs=1e-3)
    assert e["deck_bbox_mm"][2] == pytest.approx(10.0)


def test_plug_hole_and_dial_sit_either_side_of_the_transom(spec):
    t = h.transom_holes(spec)
    assert t["cord"] == pytest.approx((-8.5, 28.0, 12.5)) and t["dial"] == pytest.approx((10.75, 28.0, 7.0))
    assert h.check(spec) == []
    assert any("gland" in m for m in h.check(dict(spec, cord_hole_d=16.0, cord_nut_af=22.0)))   # an M16 nut meets the side wall
    assert any("dial" in m for m in h.check(dict(spec, dial_y=3.0)))                             # the pot's body meets the gland's nut


def test_gland_nut_clears_the_side_where_it_leans_in_below(spec):
    # at fit_z this position has 1 mm to spare; the nut's lower corner, 5 mm
    # further down, is in the side
    assert any("gland" in m and "side" in m for m in h.check(dict(spec, cord_y=-9.5)))
    c = h.transom_clearance(spec)
    assert c["gland's nut"] == pytest.approx(0.92, abs=0.03)
    assert c["dial's body"] == pytest.approx(0.60, abs=0.02)
    assert c["apart"] == pytest.approx(1.25)
    assert any("dial" in m and "side" in m for m in h.check(dict(spec, dial_y=11.0)))


def test_pillars_stand_clear_of_the_side(spec):
    assert h.check(spec) == []
    assert any("pillar" in m for m in h.check(dict(spec, ctrl_boss_d=8.0)))


def test_transom_fittings_keep_between_the_counter_and_the_lid(spec):
    assert any("gland" in m and "lid" in m for m in h.check(dict(spec, fit_z=34.0)))
    assert any("gland" in m and "counter" in m for m in h.check(dict(spec, fit_z=25.0)))


def test_controller_board_pillars_fit_the_bow(spec):
    assert h.ctrl_bosses(spec) == pytest.approx([(215.0, 11.0), (215.0, -11.0), (253.0, 11.0), (253.0, -11.0)])
    assert any("board" in m for m in h.check(dict(spec, ctrl_board=[50, 28])))    # too long: the bow closes in
    assert any("board" in m for m in h.check(dict(spec, post_x=[28, 224], post_y=[14, 14])))   # the old posts stand in it
    assert any("board" in m and "stem" in m for m in h.check(dict(spec, ctrl_z=22.0)))


def test_pillars_stand_on_the_floor_aft_and_on_the_stem_forward(spec):
    assert h.inner_floor(spec, 215.0) == pytest.approx(2.0)
    # square to a 45 degree slope, 2 mm of wall is 2.8 mm of height
    assert h.inner_floor(spec, 253.0) == pytest.approx(13.0 + 2.83, abs=0.1)
    area = math.pi * 3.5 ** 2
    aft, fwd = area * (31 - 2), area * (31 - h.inner_floor(spec, 253.0))
    assert h.boss_volume(spec) == pytest.approx(2 * aft + 2 * fwd, rel=0.005)


def test_bow_posts_moved_clear_of_the_board(spec):
    assert h.posts(spec) == pytest.approx([(28.0, 14.0), (28.0, -14.0), (216.0, 21.0), (216.0, -21.0)])
    assert h.lid_holes(spec)["deck_pilots"] == pytest.approx(h.posts(spec))


def test_deck_bolt_seats_before_its_tip_meets_the_end_of_the_pilot(spec):
    # a 5.5 mm head stops half a millimetre up the 45 degree cone from the
    # 6.5 mm bore, so at 31.0, and a 14 mm bolt's tip is then at 45.0
    b = h.deck_bolt(spec)
    assert (b["seat"], b["tip"]) == pytest.approx((31.0, 45.0))
    assert (b["spare"], b["thread"], b["lid_left"]) == pytest.approx((0.4, 3.0, 0.6))
    assert h.check(spec) == [] and h.check(h.load_spec()) == []


def test_a_deck_bolt_that_runs_out_of_pilot_or_barely_enters_it_is_refused(spec):
    def said(**change):
        return [m for m in h.check(dict(spec, **change)) if "deck bolt" in m]
    assert any("pilot's end" in m for m in said(deck_bore_h=31.0))       # 0.1 mm past the end
    assert any("pilot's end" in m for m in said(deck_bolt_l=16.0))
    assert any("in the pilot" in m for m in said(deck_bolt_l=12.0))      # 1 mm in
    # a head that slips into the clearance hole, or does not enter the bore, has no seat on the cone
    assert any("head" in m for m in said(deck_head_d=3.2)) and any("head" in m for m in said(deck_head_d=7.0))
