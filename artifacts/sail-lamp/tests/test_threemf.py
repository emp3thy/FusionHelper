import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import threemf  # noqa: E402


def box(z0, z1):
    """A 1 x 1 box from z0 to z1, faces wound outward."""
    v = [(0, 0, z0), (1, 0, z0), (1, 1, z0), (0, 1, z0),
         (0, 0, z1), (1, 0, z1), (1, 1, z1), (0, 1, z1)]
    t = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
         (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    return v, t


def test_reads_what_fusion_wrote():
    objs = threemf.read_objects(ROOT / "out" / "boom.3mf")
    assert [name for name, _v, _t in objs] == ["boom"]
    assert threemf.volume(objs[0][1], objs[0][2]) == pytest.approx(36494.3, rel=0.005)


def test_bands_and_sail_become_two_parts(tmp_path):
    # Fusion exports one mesh per body. The slicer wants one part per
    # filament: everything clear in one, every band in the other.
    src, dst = tmp_path / "bodies.3mf", tmp_path / "parts.3mf"
    threemf.write(src, [("band_01",) + box(0, 1), ("sail_01",) + box(1, 3), ("band_02",) + box(3, 4.5)])
    threemf.regroup(src, dst, "t1_hat_08")
    parts = threemf.read_objects(dst)
    assert [(name, round(threemf.volume(v, t), 6)) for name, v, t in parts] == [
        ("t1_hat_08_clear", 2.0), ("t1_hat_08_black", 2.5)]
    black = parts[1]
    assert (min(p[2] for p in black[1]), max(p[2] for p in black[1])) == (0.0, 4.5)   # nothing moved


def test_a_body_that_is_neither_band_nor_sail_is_refused(tmp_path):
    src = tmp_path / "bodies.3mf"
    threemf.write(src, [("band_01",) + box(0, 1), ("hat",) + box(1, 3)])
    with pytest.raises(ValueError, match="neither a band nor the sail: hat"):
        threemf.regroup(src, tmp_path / "parts.3mf", "hat")


def test_a_hat_with_no_bands_is_refused(tmp_path):
    src = tmp_path / "bodies.3mf"
    threemf.write(src, [("sail_01",) + box(0, 1)])
    with pytest.raises(ValueError, match="no band"):
        threemf.regroup(src, tmp_path / "parts.3mf", "hat")
