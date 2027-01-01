import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hull_geom as h  # noqa: E402
import lamp_geom as lg  # noqa: E402

# The same frozen copy of the spec that the other tests read.
BASE = Path(__file__).with_name("baseline_spec.json")


@pytest.fixture
def spec():
    return h.load_spec(BASE)


def move(m, p):
    return tuple(sum(m[i][j] * p[j] for j in range(3)) + m[i][3] for i in range(3))


def test_live_spec_can_be_built():
    assert lg.check(h.load_spec()) == []


def test_hull_stays_and_the_deck_is_lifted(spec):
    assert move(lg.place("hull", spec), (10.0, 5.0, 3.0)) == pytest.approx((10.0, 5.0, 3.0))
    assert move(lg.place("deck", spec), (145.0, 0.0, 0.0)) == pytest.approx((145.0, 0.0, 42.0))


def test_hat_stands_in_the_groove_turned_with_the_sail(spec):
    a = math.radians(12)
    assert move(lg.place("hat", spec), (0.0, 0.0, 0.0)) == pytest.approx((145.0, 0.0, 55.0))
    assert move(lg.place("hat", spec), (100.0, 0.0, 302.0)) == pytest.approx(
        (145 + 100 * math.cos(a), -100 * math.sin(a), 357.0))


def test_frame_stands_on_the_boom_with_its_open_side_to_starboard(spec):
    a = math.radians(12)
    # the foot rails' underside, 294 mm below the mast's top, lies on the boom's top
    assert move(lg.place("frame", spec), (0.0, -294.0, 6.75)) == pytest.approx((145.0, 0.0, 60.0))
    # and the tenon's foot, mid-depth, stops 0.3 mm above the lid
    assert move(lg.place("frame", spec), (0.0, -307.7, 6.75)) == pytest.approx((145.0, 0.0, 46.3))
    assert move(lg.place("frame", spec), (0.0, 0.0, 6.75))[2] == pytest.approx(354.0)                # mast top, 3 below the hat's
    open_side = move(lg.place("frame", spec), (0.0, -100.0, 13.5))
    assert (open_side[0], open_side[1]) == pytest.approx((145 - 6.75 * math.sin(a), -6.75 * math.cos(a)))
    bolt = move(lg.place("frame", spec), (10.0, -307.7, 6.75))
    assert (bolt[0], bolt[1]) == pytest.approx(h.lid_holes(spec)["mast_bolt"])


def test_the_tenon_stops_short_of_the_lid(spec):
    # the owner's rule, 2027-01-01: a printed size can be 0.1 mm out, so no part
    # may be held by two faces at once. Three printed sizes meet here (plinth,
    # boom, tenon), so the tenon is 0.3 mm shorter than the two it passes through.
    assert lg.tenon_gap(spec) == pytest.approx(0.3)
    assert lg.check(spec) == []
    assert any("tenon" in said for said in lg.check(dict(spec, tenon_l=14.0)))
    assert any("tenon" in said for said in lg.check(dict(spec, tenon_l=13.95)))
    assert lg.check(dict(spec, tenon_l=13.9)) == []


def test_boom_sits_on_the_plinth(spec):
    a = math.radians(12)
    assert move(lg.place("boom", spec), (60.0, 0.0, 0.0)) == pytest.approx((145 + 60 * math.cos(a), -60 * math.sin(a), 52.0))


def test_every_move_is_rigid(spec):
    for part in lg.PARTS:
        m = lg.place(part, spec)
        for i in range(3):
            for j in range(3):
                dot = sum(m[k][i] * m[k][j] for k in range(3))
                assert dot == pytest.approx(1.0 if i == j else 0.0)
        det = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
               + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
        assert det == pytest.approx(1.0)                      # a turn, never a mirror


def test_lamp_height(spec):
    assert lg.bbox(spec)[2] == pytest.approx(357.0, abs=0.05)


def test_the_hull_is_longer_and_wider_than_the_turned_sail(spec):
    assert lg.bbox(spec)[:2] == pytest.approx((283.55, 80.0), abs=0.05)
    # turned square across the hull, the 243 mm boom sets the width
    across = lg.bbox(dict(spec, yaw=90.0))
    assert across[:2] == pytest.approx((283.55, 243.0), abs=0.05)


def test_bodies_are_named_from_the_bed_up_and_coloured(spec):
    rows = lg.bodies(spec)
    assert len(rows) == 26 and len(set(r[1] for r in rows)) == 26
    assert rows[:5] == [("hull", "hull_under", 0.0, "white"), ("hull", "hull_topsides", 15.0, "white"),
                        ("deck", "deck", 0.0, "white"), ("boom", "boom", 0.0, "black"),
                        ("frame", "frame", 0.0, "black")]
    hat = rows[5:]
    assert [r[1] for r in hat[:3]] == ["band_01", "sail_01", "band_02"] and hat[-1][1] == "band_11"
    assert [r[2] for r in hat] == sorted(r[2] for r in hat)
    assert all(r[3] == ("black" if r[1].startswith("band_") else "clear") for r in hat)


def test_each_part_is_one_component_holding_its_own_bodies(spec):
    held = lg.components(spec)
    assert tuple(held) == ("hull", "deck", "boom", "frame", "hat")
    assert held["hull"] == ("hull_under", "hull_topsides") and len(held["hat"]) == 21
    assert held["deck"] == ("deck",) and held["boom"] == ("boom",) and held["frame"] == ("frame",)
    assert [name for names in held.values() for name in names] == [row[1] for row in lg.bodies(spec)]


def test_every_bolt_joins_two_parts_where_they_meet(spec):
    rows = lg.bolts(spec)
    assert [(r[0], r[1], r[4]) for r in rows] == (
        [("hull_under", "deck", 42.0)] * 4 + [("deck", "frame", 46.0)] + [("deck", "boom", 52.0)] * 2)
    assert [r[2:4] for r in rows[:4]] == h.posts(spec)
    assert rows[4][2:4] == pytest.approx(move(lg.place("frame", spec), (10.0, -307.7, 6.75))[:2])
    assert rows[6][2:4] == pytest.approx(move(lg.place("boom", spec), (60.0, 0.0, 0.0))[:2])


def test_a_fault_in_the_sail_or_the_base_stops_the_lamp(spec):
    assert lg.check(spec) == []
    assert lg.check(dict(spec, tip_gap=2.0)) and lg.check(dict(spec, plate_t=12.0))


def test_each_part_stands_on_one_face_and_clears_the_rest(spec):
    rows = lg.joints(spec)
    touching = [r[:2] for r in rows if r[2:] == (0.0, 0.02)]
    assert touching == [("deck", "hull_under"), ("boom", "deck"), ("frame", "boom"), ("band_01", "boom")]
    # the frame meets the deck nowhere: 0.2 mm each side of the tenon, 0.3 mm under it
    assert rows[-1][:2] == ("frame", "deck") and rows[-1][2:] == pytest.approx((0.15, 0.25))
    # a tenon only 0.1 mm short of the lid is then the nearest the two come
    assert lg.joints(dict(spec, tenon_l=13.9))[-1][2:] == pytest.approx((0.05, 0.15))
