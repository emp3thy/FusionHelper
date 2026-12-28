import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make_sail_lamp as m  # noqa: E402
import sail_geom as g  # noqa: E402


@pytest.mark.parametrize("part", ["frame", "hat", "boom"])
def test_generated_script_is_whole(part):
    text = m.render(part, g.load_spec(), part)
    compile(text, part + "_author.py", "exec")
    for needle in ("FH_ATTEMPT = 1", "FH_OPTS", "INTERFERENCE_ALLOWED = []",
                   "from fusionhelper.buildkit import *", "def run(_context: str):",
                   "already exists; document not clean"):
        assert needle in text
    assert "createByReal" not in text
    assert "except" not in text                      # R9: no exception handling


def test_frame_tables_follow_the_spec():
    ns = {}
    text = m.render("frame", g.load_spec(), "frame")
    exec(text.split("import adsk.core")[0], ns)      # the tables come before the imports
    names = [p[0] for p in ns["PARAMS"]]
    assert names[:4] == ["frame_d", "mast_w", "chan_w", "step_w"]
    assert [n for n in names if n.startswith("len_")] == ["len_%02d" % i for i in range(1, 12)]
    assert dict((p[0], p[1]) for p in ns["PARAMS"])["len_11"] == "108.5000 mm"
    assert ns["EXPECT"]["bbox_mm"] == (231.0, 310.0, 12.0)


def test_t1_frame_has_three_rows_and_no_bolt():
    spec = g.load_spec(overrides=g.t1_overrides())
    ns = {}
    exec(m.render("frame", spec, "t1_frame").split("import adsk.core")[0], ns)
    names = [p[0] for p in ns["PARAMS"]]
    assert [n for n in names if n.startswith("len_")] == ["len_09", "len_10", "len_11"]
    assert "pilot_d" not in names
    assert dict((p[0], p[1]) for p in ns["PARAMS"])["arm_h_b"] == "7.5 mm"


def test_generator_refuses_an_unbuildable_spec(tmp_path, capsys):
    assert m.main(["frame", "--set", "tip_gap=2", "--out-dir", str(tmp_path)]) == 1
    assert "tip" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())


def test_hat_tables_follow_the_spec():
    ns = {}
    exec(m.render("hat", g.load_spec(), "hat").split("import adsk.core")[0], ns)
    assert [p[0] for p in ns["PARAMS"]] == ["hat_d", "edge_r", "skin"]
    assert ns["OUTLINE"][0] == pytest.approx((7.0, 301.0))
    assert ns["OUTLINE"][-1] == pytest.approx((119.0, 11.0))
    assert ns["EXPECT"]["bbox_mm"] == (238.0, 16.0, 301.0)
    assert ns["EXPECT"]["no_overhang_below_mm"] == 281.0


def test_hat_slice_and_layer_file(tmp_path):
    assert m.main(["hat", "--t1", "--set", "skin=0.6", "--name", "t1_hat_06", "--out-dir", str(tmp_path)]) == 0
    text = (tmp_path / "t1_hat_06_author.py").read_text(encoding="utf-8")
    assert '("slice_z", "67 mm"' in text and '("skin", "0.6 mm"' in text
    import json
    layers = json.loads((tmp_path / "out" / "t1_hat_06_layers.json").read_text(encoding="utf-8"))
    assert [c["z"] for c in layers["changes"]] == [11.0, 32.0, 38.0, 59.0, 65.0]


def test_boom_tables_follow_the_spec():
    ns = {}
    exec(m.render("boom", g.load_spec(), "boom").split("import adsk.core")[0], ns)
    p = dict((x[0], x[1]) for x in ns["PARAMS"])
    assert (p["boom_l"], p["boom_w"], p["boom_h"]) == ("243 mm", "21 mm", "8 mm")
    assert (p["groove_c"], p["groove_d"], p["slot_c"]) == ("0.3 mm", "5 mm", "0.2 mm")
    assert ns["EXPECT"]["bbox_mm"] == (243.0, 21.0, 8.0)
    assert ns["EXPECT"]["groove_w_mm"] == pytest.approx(1.4)


def test_boom_exempts_only_the_symmetric_bolt_spacing_from_the_liveness_sweep():
    # Moving two holes apart symmetrically changes no volume, area, centroid or
    # box, so the sweep would call bolt_off dead. The boom script proves it
    # live itself; every other parameter of every part stays in the sweep.
    def dead(part):
        ns = {}
        text = m.render(part, g.load_spec(), part)
        assert text.count("EXPECT_DEAD = ") == 1
        exec(text.split("import adsk.core")[0], ns)
        assert "expect_dead" not in ns["FH_OPTS"]
        return tuple(ns["EXPECT_DEAD"])
    assert dead("boom") == ("bolt_off",)
    assert dead("frame") == () and dead("hat") == ()


COMMITTED = [
    ("frame", ["frame"]),
    ("t1_frame", ["frame", "--t1"]),
    ("hat", ["hat"]),
    ("t1_hat_06", ["hat", "--t1", "--set", "skin=0.6"]),
    ("t1_hat_08", ["hat", "--t1"]),
    ("t1_hat_10", ["hat", "--t1", "--set", "skin=1.0"]),
    ("boom", ["boom"]),
]


@pytest.mark.parametrize("name,args", COMMITTED)
def test_committed_script_is_what_the_generator_writes(tmp_path, name, args):
    # A generated script that was edited by hand, or left behind when the
    # generator changed, is not the script that would be built next time.
    import pathlib
    assert m.main(args + ["--name", name, "--out-dir", str(tmp_path)]) == 0
    fresh = (tmp_path / ("%s_author.py" % name)).read_text(encoding="utf-8")
    committed = (pathlib.Path(m.__file__).parent / ("%s_author.py" % name)).read_text(encoding="utf-8")
    assert fresh == committed
