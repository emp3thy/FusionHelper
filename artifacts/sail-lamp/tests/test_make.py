import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make_sail_lamp as m  # noqa: E402
import sail_geom as g  # noqa: E402


@pytest.mark.parametrize("part", ["frame"])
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
