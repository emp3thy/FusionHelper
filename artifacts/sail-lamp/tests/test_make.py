import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import hull_geom as hg  # noqa: E402
import lamp_geom as lg  # noqa: E402
import make_sail_lamp as m  # noqa: E402
import sail_geom as g  # noqa: E402
import session  # noqa: E402

BASE = Path(__file__).with_name("baseline_spec.json")      # the design these tests describe


@pytest.mark.parametrize("part", ["frame", "hat", "boom", "hull", "deck", "lamp"])
def test_generated_script_is_whole(part):
    text = m.render(part, g.load_spec(BASE), part)
    compile(text, part + "_author.py", "exec")
    for needle in ("FH_ATTEMPT = 1", "FH_OPTS", "INTERFERENCE_ALLOWED = []",
                   "from fusionhelper.buildkit import *", "def run(_context: str):",
                   "already exists; document not clean"):
        assert needle in text
    assert "createByReal" not in text
    assert "except" not in text                      # R9: no exception handling


def test_frame_tables_follow_the_spec():
    ns = {}
    text = m.render("frame", g.load_spec(BASE), "frame")
    exec(text.split("import adsk.core")[0], ns)      # the tables come before the imports
    names = [p[0] for p in ns["PARAMS"]]
    assert names[:4] == ["frame_d", "mast_w", "chan_w", "step_w"]
    assert [n for n in names if n.startswith("len_")] == ["len_%02d" % i for i in range(1, 12)]
    assert dict((p[0], p[1]) for p in ns["PARAMS"])["len_11"] == "108.0000 mm"
    assert ns["EXPECT"]["bbox_mm"] == (230.0, 307.7, 13.5)


def test_t1_frame_has_three_rows_and_no_bolt():
    spec = g.load_spec(BASE, overrides=g.t1_overrides())
    ns = {}
    exec(m.render("frame", spec, "t1_frame").split("import adsk.core")[0], ns)
    names = [p[0] for p in ns["PARAMS"]]
    assert [n for n in names if n.startswith("len_")] == ["len_09", "len_10", "len_11"]
    assert "pilot_d" not in names
    assert dict((p[0], p[1]) for p in ns["PARAMS"])["arm_h_b"] == "8.5 mm"


def test_generator_refuses_an_unbuildable_spec(tmp_path, capsys):
    assert m.main(["frame", "--spec", str(BASE), "--set", "tip_gap=2", "--out-dir", str(tmp_path)]) == 1
    assert "tip" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())


def test_hat_tables_follow_the_spec():
    ns = {}
    exec(m.render("hat", g.load_spec(BASE), "hat").split("import adsk.core")[0], ns)
    assert [p[0] for p in ns["PARAMS"]] == ["hat_d", "edge_r", "skin"]
    assert ns["OUTLINE"][0] == pytest.approx((7.0, 302.0))
    assert ns["OUTLINE"][-1] == pytest.approx((119.0, 12.0))
    assert ns["EXPECT"]["bbox_mm"] == (238.0, 17.5, 302.0)
    assert ns["EXPECT"]["no_overhang_below_mm"] == 282.0


def test_hat_carries_its_bands_to_cut_into_bodies():
    # The bands are part of the model: the script cuts the shell at every
    # colour change, so the stripes show in Fusion and reach the slicer as parts.
    ns = {}
    exec(m.render("hat", g.load_spec(BASE), "hat").split("import adsk.core")[0], ns)
    assert tuple(ns["BANDS"]) == tuple(g.band_table(g.load_spec(BASE)))
    assert ns["BANDS"][0] == (0.0, 12.0, "dark") and ns["BANDS"][-1] == (275.0, 302.0, "dark")
    assert ns["FH_OPTS"]["max_bodies"] >= len(ns["BANDS"])


def test_the_9_mm_band_slice_is_a_model_of_its_own(tmp_path):
    # With the bands in the model, a different band height is a different model.
    args = dict(m.BUILDS)["t1_hat_08_band9"]
    assert "--layers-only" not in args
    assert m.main(args + ["--spec", str(BASE), "--name", "t1_hat_08_band9", "--out-dir", str(tmp_path)]) == 0
    ns = {}
    exec((tmp_path / "t1_hat_08_band9_author.py").read_text(encoding="utf-8").split("import adsk.core")[0], ns)
    assert (32.0, 41.0, "dark") in ns["BANDS"]
    assert ns["BANDS"][-1] == (59.0, 68.0, "dark")


def test_hat_slice_and_layer_file(tmp_path):
    assert m.main(["hat", "--spec", str(BASE), "--t1", "--set", "skin=0.6", "--name", "t1_hat_06", "--out-dir", str(tmp_path)]) == 0
    text = (tmp_path / "t1_hat_06_author.py").read_text(encoding="utf-8")
    assert '("slice_z", "68 mm"' in text and '("skin", "0.6 mm"' in text
    import json
    layers = json.loads((tmp_path / "out" / "t1_hat_06_layers.json").read_text(encoding="utf-8"))
    assert [c["z"] for c in layers["changes"]] == [12.0, 32.0, 39.0, 59.0, 66.0]


def test_boom_tables_follow_the_spec():
    ns = {}
    exec(m.render("boom", g.load_spec(BASE), "boom").split("import adsk.core")[0], ns)
    p = dict((x[0], x[1]) for x in ns["PARAMS"])
    assert (p["boom_l"], p["boom_w"], p["boom_h"]) == ("243 mm", "22.5 mm", "8 mm")
    assert (p["groove_c"], p["groove_d"], p["slot_c"]) == ("0.3 mm", "5 mm", "0.2 mm")
    assert ns["EXPECT"]["bbox_mm"] == (243.0, 22.5, 8.0)
    assert ns["EXPECT"]["groove_w_mm"] == pytest.approx(1.4)


def test_only_symmetric_spacings_are_exempt_from_the_liveness_sweep():
    # Moving two holes apart symmetrically changes no volume, area, centroid or
    # box, so the sweep would call these dead: the boom's bolt_off, the hull's
    # two pairs of posts and its board pillars, and in the deck the holes that
    # match the boom and the posts. Those scripts prove them live themselves; every other parameter of every part stays in the sweep.
    def dead(part):
        ns = {}
        text = m.render(part, g.load_spec(BASE), part)
        assert text.count("EXPECT_DEAD = ") == 1
        exec(text.split("import adsk.core")[0], ns)
        assert "expect_dead" not in ns["FH_OPTS"]
        return tuple(ns["EXPECT_DEAD"])
    assert dead("boom") == ("bolt_off",) and dead("hull") == ("post_aft_y", "post_fwd_y", "ctrl_y")
    assert dead("deck") == ("boom_bolt_off", "post_aft_y", "post_fwd_y")
    assert dead("frame") == () and dead("hat") == ()


def test_hull_tables_follow_the_spec():
    ns = {}
    spec = g.load_spec(BASE)
    exec(m.render("hull", spec, "hull").split("import adsk.core")[0], ns)
    names = [p[0] for p in ns["PARAMS"]]
    for want in ("hull_h", "side_lean", "bilge_c", "hull_wall", "wl", "post_d", "deck_bore_d", "deck_bore_h", "deck_clear_d"):
        assert want in names
    assert len(ns["BOTTOM"]) > 100                                  # the whole outline at z = 0, both sides
    assert set((x, -y) for x, y in ns["BOTTOM"]) == set(ns["BOTTOM"])
    assert [tuple(p) for p in ns["PROFILE"]][-2:] == [(283.5486, 46.0), (8.0, 46.0)]      # a flat top, one edge
    assert len(ns["POSTS"]) == 4 and ns["EXPECT"]["bbox_mm"] == pytest.approx((283.55, 80.0, 46.0), abs=0.1)
    # the supply's two ends and the mast, against the cavity 2 mm inside the outline
    assert ns["CAVITY_X"] == (42.0, 145.0, 209.0)
    cavity = hg.outline_at(spec, 42.0, inset=2.0, n=2000)
    for x, half in zip(ns["CAVITY_X"], ns["EXPECT"]["cavity_42_mm"]):
        assert half == pytest.approx(min(cavity, key=lambda p: abs(p[0] - x))[1], abs=0.05)


def test_hull_tables_carry_the_fittings():
    ns = {}
    spec = g.load_spec(BASE)
    exec(m.render("hull", spec, "hull").split("import adsk.core")[0], ns)
    p = dict((x[0], x[1]) for x in ns["PARAMS"])
    assert (p["cord_hole_d"], p["dial_hole_d"], p["fit_z"]) == ("12.5 mm", "7 mm", "28 mm")
    assert (p["ctrl_z"], p["ctrl_boss_d"], p["ctrl_pilot_d"]) == ("31 mm", "7 mm", "2.6 mm")
    # name, centre (y, z), and the parameters that place and size it
    assert [(h[0], h[1], h[2]) for h in ns["HOLES"]] == [("cord", -8.5, 28.0), ("dial", 10.75, 28.0)]
    assert [h[3:] for h in ns["HOLES"]] == [("cord_y", "cord_hole_d"), ("dial_y", "dial_hole_d")]
    assert [b[:2] for b in ns["BOSSES"]] == hg.ctrl_bosses(spec)
    assert all(p[n] == "%g mm" % abs(v) for b in ns["BOSSES"] for v, n in zip(b[:2], b[2:]))
    # two round holes through a 2 mm wall (the owner's choice, 2027-01-01: the
    # slicer decides whether they need supports)
    e = ns["EXPECT"]
    assert e["transom_holes_mm3"] == pytest.approx(2 * sum(3.14159265 * r * r for r in (6.25, 3.5)), rel=1e-4)
    assert "def teardrop(" not in m.render("hull", spec, "hull")
    assert e["ctrl_pilots_mm3"] == pytest.approx(4 * 3.14159265 * 1.3 ** 2 * 8, rel=1e-4)
    # each pair of posts has a spacing of its own
    assert (p["post_aft_y"], p["post_fwd_y"]) == ("14 mm", "21 mm")
    assert [q[3] for q in ns["POSTS"]] == ["post_aft_y", "post_aft_y", "post_fwd_y", "post_fwd_y"]


def test_hull_is_a_build():
    assert "hull" in dict(m.BUILDS)


def test_hull_is_checked_by_its_own_geometry(tmp_path, capsys):
    # a plate this thick lifts the supply into the lid: only hull_geom sees it
    assert m.main(["hull", "--spec", str(BASE), "--set", "plate_t=12", "--out-dir", str(tmp_path)]) == 1
    assert "under the lid" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())


def test_deck_tables_follow_the_spec():
    ns = {}
    exec(m.render("deck", g.load_spec(BASE), "deck").split("import adsk.core")[0], ns)
    p = dict((x[0], x[1]) for x in ns["PARAMS"])
    assert (p["lid_t"], p["plinth_h"], p["yaw"]) == ("4 mm", "6 mm", "12 deg")
    assert p["side_lean"] == "5.6 deg"                                # the lid's edge leans with the hull's side
    assert len(ns["LID"]) > 100 and len(ns["PLINTH"]) == 4
    assert set(ns["HOLES"]) == {"mast_bolt", "wire", "boom_bolts", "deck_pilots"}
    assert ns["EXPECT"]["bbox_mm"][2] == pytest.approx(10.0)


def test_deck_lid_is_the_outline_the_geometry_gives():
    ns = {}
    spec = g.load_spec(BASE)
    exec(m.render("deck", spec, "deck").split("import adsk.core")[0], ns)
    assert set((x, -y) for x, y in ns["LID"]) == set(ns["LID"])       # both sides
    assert ns["LID_X"] == (42.0, 145.0, 209.0)                        # the stations the hull measures
    # 0.1 mm inside the cavity, which is 2 mm inside the outline, near the
    # underside and near the top: the edge leans with the hull's side
    assert ns["LID_Z"] == (0.5, 3.5)
    for up, row in zip(ns["LID_Z"], ns["EXPECT"]["lid_half_mm"]):
        lid = hg.outline_at(spec, 42.0 + up, inset=2.1, n=2000)
        for x, half in zip(ns["LID_X"], row):
            assert half == pytest.approx(hg.y_on(lid, x), abs=0.005)
    low, high = ns["EXPECT"]["lid_half_mm"]
    # the lean is square to the outline, so across the hull it is that or a little more
    lean = 3 * math.tan(math.radians(5.6))
    assert all(lean - 0.002 <= b - a < lean + 0.02 for a, b in zip(low, high))
    # the ends at those heights: the stern upright, the bow leaning with the stem
    aft, fwd_low, fwd_top = hg.lid_ends(spec)
    for up, ends in zip(ns["LID_Z"], ns["EXPECT"]["lid_ends_mm"]):
        assert ends == pytest.approx((aft, fwd_low + (fwd_top - fwd_low) * up / 4), abs=1e-3)
    # the drawn outline runs past both ends and the side view cuts them
    xs = [x for x, _ in ns["LID"]]
    assert min(xs) == pytest.approx(aft - 1, abs=1e-3) and max(xs) == pytest.approx(fwd_top + 1, abs=1e-3)
    assert ns["LID_SIDE"] == tuple((round(x, 4), round(z, 4)) for x, z in hg.lid_side_view(spec))
    assert ns["ACROSS"] == "120 mm"


def test_deck_holes_are_on_the_right_side_of_the_mast():
    # the bow is at +x and starboard at -y; the sail's forward end and the
    # frame's open side both lie to starboard
    ns = {}
    exec(m.render("deck", g.load_spec(BASE), "deck").split("import adsk.core")[0], ns)
    (bx, by), (wx, wy) = ns["HOLES"]["mast_bolt"], ns["HOLES"]["wire"]
    assert bx > 145 and by < 0
    assert (wx, wy) == pytest.approx((144.740, -1.223), abs=0.001)
    aft, fwd = ns["HOLES"]["boom_bolts"]
    assert aft[1] > 0 > fwd[1] and fwd[0] > aft[0]
    # all of the wire hole and the mast bolt lie within the slot, so the
    # tenon stands on the lid round them
    e = ns["EXPECT"]
    assert len(e["wire_corners_mm"]) == len(e["slot_corners_mm"]) == 4
    assert sum(x for x, _ in e["wire_corners_mm"]) / 4 == pytest.approx(wx, abs=0.001)
    assert sum(y for _, y in e["wire_corners_mm"]) / 4 == pytest.approx(wy, abs=0.001)


def test_deck_is_a_build():
    assert "deck" in dict(m.BUILDS)


def test_deck_is_checked_by_its_own_geometry(tmp_path, capsys):
    # a plinth this long runs off the lid: only hull_geom sees it
    assert m.main(["deck", "--spec", str(BASE), "--set", "plinth_l=260", "--out-dir", str(tmp_path)]) == 1
    assert "plinth corner" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())


def test_lamp_tables_place_every_part():
    ns = {}
    spec = g.load_spec(BASE)
    exec(m.render("lamp", spec, "lamp").split("import adsk.core")[0], ns)
    assert tuple(ns["PLACES"]) == lg.PARTS
    for part, rows in ns["PLACES"].items():
        for got, want in zip(rows, lg.place(part, spec), strict=True):
            assert got == pytest.approx(want)
    assert [tuple(b) for b in ns["BODIES"]] == lg.bodies(spec)
    assert len(ns["BOLTS"]) == 7
    # nothing in it is parametric, and every body goes through the interference check
    assert ns["PARAMS"] == () and ns["FH_OPTS"]["liveness"] is False
    assert ns["FH_OPTS"]["max_bodies"] >= len(ns["BODIES"]) and ns["INTERFERENCE_ALLOWED"] == []
    heights = dict((h[0], h[1:]) for h in ns["HEIGHTS"])
    assert heights["frame_foot"] == ("frame", "low", pytest.approx(46.3)) and heights["frame_top"] == ("frame", "high", 354.0)
    assert heights["boom_underside"] == ("boom", "low", 52.0) and heights["plinth_top"] == ("deck", "high", 52.0)
    assert heights["hat_foot"] == ("hat", "low", 55.0) and heights["hat_top"] == ("hat", "high", 357.0)
    assert ns["EXPECT"]["bbox_mm"] == pytest.approx(lg.bbox(spec), abs=1e-3)


def test_lamp_script_makes_one_component_per_part_and_measures_the_close_pass():
    ns = {}
    spec = g.load_spec(BASE)
    text = m.render("lamp", spec, "lamp")
    exec(text.split("import adsk.core")[0], ns)
    assert ns["COMPONENTS"] == lg.components(spec)
    # the boom's forward end passes over the hull's side near the bow
    # and the deck lies 0.1 mm inside the hull: at least, and at most. The frame
    # stands on the boom: the two touch, and the check for overlaps says they do not share space
    assert ns["APART"][:2] == (("boom", "hull_topsides", 0.5, None), ("deck", "hull_topsides", 0.05, 0.15))
    # every joint between two parts: the four faces a part stands on touch, and
    # the tenon has 0.2 mm each side in the plinth's slot, less than the 0.3 mm under its foot
    assert ns["APART"][2:] == (("deck", "hull_under", 0.0, 0.02), ("boom", "deck", 0.0, 0.02),
                               ("frame", "boom", 0.0, 0.02), ("band_01", "boom", 0.0, 0.02),
                               ("frame", "deck", pytest.approx(0.15), pytest.approx(0.25)))
    assert "root.bRepBodies.add(" not in text                # every body goes into a component


def test_lamp_expects_what_each_part_measured_when_it_was_built(tmp_path):
    line = 'FH_RESULT {"part": "%s", "volume_mm3": %s}'
    for part, size in (("deck", 10.5), ("boom", 20.0), ("frame", 30.0), ("hat", 40.0)):
        (tmp_path / (part + ".log")).write_text("SUCCESS=True\n" + line % (part, size) + "\n", encoding="utf-8")
    (tmp_path / "hull.log").write_text(
        'FH_RESULT {"pieces_mm3": {"hull_topsides": 1.0, "hull_under": 2.0}, "volume_mm3": 3.0}\n', encoding="utf-8")
    assert m.built_volumes(tmp_path) == (
        {"hull": 3.0, "deck": 10.5, "boom": 20.0, "frame": 30.0, "hat": 40.0},
        {"hull_topsides": 1.0, "hull_under": 2.0})
    (tmp_path / "boom.log").write_text("SUCCESS=False\n", encoding="utf-8")
    with pytest.raises(ValueError, match="boom.log"):
        m.built_volumes(tmp_path)


def test_the_smt_folder_is_filled_in_only_when_the_lamp_is_sent():
    text = m.render("lamp", g.load_spec(BASE), "lamp")
    assert text.count('\nSMT_DIR = ""') == 1
    ns = {}
    line = [ln for ln in session.with_smt_dir(text, Path("C:/some where/out")).splitlines() if ln.startswith("SMT_DIR")]
    exec(line[0], ns)
    assert ns["SMT_DIR"] == "C:/some where/out"
    other = m.render("boom", g.load_spec(BASE), "boom")
    assert session.with_smt_dir(other, Path("C:/out")) == other


COMMITTED = [(name, args) for name, args in m.BUILDS if "--layers-only" not in args]


@pytest.mark.parametrize("name,args", COMMITTED)
def test_committed_script_is_what_the_generator_writes(tmp_path, name, args):
    # A generated script that was edited by hand, or left behind when the
    # spec or the generator changed, is not the script that would be built
    # next time. This one reads the live spec.json.
    if m.main(args + ["--name", name, "--out-dir", str(tmp_path)]) != 0:
        pytest.skip("the generator refuses %s for the live spec" % name)
    fresh = (tmp_path / ("%s_author.py" % name)).read_text(encoding="utf-8")
    committed = (Path(m.__file__).parent / ("%s_author.py" % name)).read_text(encoding="utf-8")
    assert fresh == committed


def test_all_writes_every_script_and_layer_table(tmp_path):
    assert m.main(["all", "--spec", str(BASE), "--out-dir", str(tmp_path)]) == 0
    scripts = sorted(p.name for p in tmp_path.glob("*_author.py"))
    assert scripts == ["boom_author.py", "deck_author.py", "frame_author.py", "hat_author.py", "hull_author.py",
                       "lamp_author.py", "t1_frame_author.py",
                       "t1_hat_06_author.py", "t1_hat_08_author.py", "t1_hat_08_band9_author.py",
                       "t1_hat_10_author.py"]
    tables = sorted(p.name for p in (tmp_path / "out").glob("*_layers.json"))
    assert tables == ["hat_layers.json", "t1_hat_06_layers.json", "t1_hat_08_band9_layers.json",
                      "t1_hat_08_layers.json", "t1_hat_10_layers.json"]


def test_all_names_the_build_it_cannot_make(tmp_path, capsys):
    # groove_c 0.4 is a T1 outcome; with it the 1.0 mm slice no longer fits the boom
    spec = json.loads(BASE.read_text(encoding="utf-8"))
    spec["groove_c"] = 0.4
    changed = tmp_path / "spec.json"
    changed.write_text(json.dumps(spec), encoding="utf-8")
    assert m.main(["all", "--spec", str(changed), "--out-dir", str(tmp_path)]) == 1
    said = capsys.readouterr().out
    assert "t1_hat_10: cannot build" in said
    assert (tmp_path / "frame_author.py").exists() and not (tmp_path / "t1_hat_10_author.py").exists()


def test_layer_height_is_the_slicers_not_always_a_fifth_of_a_millimetre(tmp_path):
    args = ["hat", "--spec", str(BASE), "--out-dir", str(tmp_path), "--layers-only"]
    assert m.main(args + ["--layer-h", "0.1"]) == 0
    table = json.loads((tmp_path / "out" / "hat_layers.json").read_text(encoding="utf-8"))
    assert table["layer_h"] == 0.1 and table["changes"][0] == {"z": 12.0, "to": "lit"}
    with pytest.raises(ValueError, match="32 mm is not a whole number of 0.12 mm layers"):
        m.main(args + ["--layer-h", "0.12"])


def test_set_refuses_a_key_the_spec_does_not_have(tmp_path, capsys):
    # skin_t for skin wrote a 0.8 mm slice under the name of a 0.6 mm one
    assert m.main(["hat", "--spec", str(BASE), "--t1", "--set", "skin_t=0.6",
                   "--out-dir", str(tmp_path)]) == 2
    assert "skin_t" in capsys.readouterr().out
    assert not list(tmp_path.glob("*_author.py"))


def test_set_reads_true_and_false_as_such(tmp_path, capsys):
    assert m.main(["frame", "--spec", str(BASE), "--set", "mast_bolt=False",
                   "--out-dir", str(tmp_path)]) == 0
    ns = {}
    exec((tmp_path / "frame_author.py").read_text(encoding="utf-8").split("import adsk.core")[0], ns)
    assert ns["SPEC"]["mast_bolt"] is False and ns["PILOT"] is None
    assert "bolt_u" not in [p[0] for p in ns["PARAMS"]]
    assert m.main(["frame", "--spec", str(BASE), "--set", "mast_bolt=maybe",
                   "--out-dir", str(tmp_path)]) == 2
    assert "mast_bolt" in capsys.readouterr().out


def _mm(expr, params):
    """A Fusion length expression worked out in millimetres."""
    text = expr.replace(" mm", "")
    for name in sorted(params, key=len, reverse=True):
        text = text.replace(name, "(%r)" % params[name])
    return eval(text, {"abs": abs})


@pytest.mark.parametrize("overrides", [{}, g.t1_overrides()])
def test_notch_rectangles_cut_only_the_mast_wall(overrides):
    # The notch table once reached 1 mm past the mast's side, into the arm
    # below the strip step; Fusion's volume check caught it, this catches it
    # before Fusion is asked.
    spec = g.load_spec(BASE, overrides=overrides)
    ns = {}
    exec(m.render("frame", spec, "x").split("import adsk.core")[0], ns)
    params = {}
    for name, expr, _unit, _note in ns["PARAMS"]:
        params[name] = _mm(expr, params)
    hm, hc = spec["mast_w"] / 2, spec["chan_w"] / 2
    area = 0.0
    for cx, hx, _cy, hy in ns["NOTCH_A_RECTS"] + ns["NOTCH_B_RECTS"]:
        lo, hi = sorted((abs(_mm(cx, params)) - _mm(hx, params), abs(_mm(cx, params)) + _mm(hx, params)))
        assert hi == pytest.approx(hm)                # stops at the mast's side
        assert lo < hc                                # and opens into the channel
        area += (hm - hc) * 2 * _mm(hy, params)       # the part of it that is wall
    assert area * spec["notch_w"] == pytest.approx(ns["EXPECT"]["frame_notch_mm3"])


@pytest.mark.parametrize("overrides", [{}, g.t1_overrides()])
def test_run_rectangles_cut_the_groove_and_the_wall_at_the_tip(overrides):
    spec = g.load_spec(BASE, overrides=overrides)
    ns = {}
    exec(m.render("frame", spec, "x").split("import adsk.core")[0], ns)
    names = [p[0] for p in ns["PARAMS"]]
    assert names[names.index("step_d_b") + 1:][:4] == ["run_h", "run_d", "run_up", "run_cross"]
    params = {}
    for name, expr, _unit, _note in ns["PARAMS"]:
        params[name] = _mm(expr, params)

    def box(r):
        cx, hx, cy, hy = (_mm(e, params) for e in r)
        return (cx - hx, cy - hy, cx + hx, cy + hy)

    # The areas below cannot see a groove drawn too high: its crossing, drawn
    # from the groove's lower edge to the arm's top, makes up the difference.
    # So each groove and each wall is also compared, place for place, with the
    # rectangles sail_geom.check() vouches for. Those have v = 0 at the sail's
    # foot; the frame's document has Y = 0 at the mast's top. The shift is
    # therefore the height of the mast's top above the foot, which the script
    # writes as frame_l less the tenon.
    rects = g.frame_rects(spec)
    mast_top = rects["body"][0][3]
    assert params["frame_l"] - params["tenon_l"] == pytest.approx(mast_top)

    def in_sail(r):
        u0, y0, u1, y1 = box(r)
        return (u0, y0 + mast_top, u1, y1 + mast_top)

    def near(v):
        return pytest.approx(v, abs=1e-3, rel=0)      # len_NN is written to four decimals

    grooves = [r for r in rects["run"] if r[3] - r[1] == near(spec["run_h"])]
    walls = [r for r in rects["run"] if r not in grooves]
    drawn = [in_sail(r) for r in ns["RUN_A_RECTS"] + ns["RUN_B_RECTS"]]
    crossings = [in_sail(r) for r in ns["CROSS_A_RECTS"] + ns["CROSS_B_RECTS"]]
    assert len(drawn) == len(grooves) == len(walls) == len(crossings) > 0
    for want in grooves:
        assert sum(got == near(want) for got in drawn) == 1, "no groove drawn at %r" % (want,)
    for u0, v0, u1, v1 in walls:
        over = [c for c in crossings if (c[0], c[2]) == near((u0, u1))
                and c[1] <= v0 + 1e-3 and c[3] >= v1 - 1e-3]
        assert len(over) == 1, "no crossing drawn over the wall at %r" % ((u0, v0, u1, v1),)

    hm, steps, runs = spec["mast_w"] / 2, [], []
    for side in "AB":
        step, run, cross = (ns["%s_%s_RECTS" % (kind, side)] for kind in ("CUT", "RUN", "CROSS"))
        assert len(run) == len(cross) == len(step)
        for r, c in zip(run, cross):
            (x0, _y0, x1, _y1), (cx0, _cy0, cx1, _cy1) = box(r), box(c)
            assert min(abs(x0), abs(x1)) == pytest.approx(hm)                     # the groove starts at the mast's side
            assert max(abs(cx0), abs(cx1)) == pytest.approx(max(abs(x0), abs(x1)))    # the crossing is at the tip
        steps += [box(r) for r in step]
        runs += [box(r) for r in run + cross]
    # what these cuts remove that the strip steps had not: the grooves and the walls at the tips
    removed = g.rect_union_area(steps + runs) - g.rect_union_area(steps)
    assert removed * spec["run_d"] == pytest.approx(ns["EXPECT"]["frame_run_mm3"])
