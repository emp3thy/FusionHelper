# Sail Lamp: Sail Assembly and T1 Test Kit Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Model the sail lamp's frame, hat and boom in Fusion from one spec file, and produce the printable pieces for test T1.

**Architecture:** One `spec.json` holds every number. A pure-Python geometry module turns it into tables and closed-form expectations and is tested offline. A generator writes one Fusion authoring script per part (generated tables in front of hand-written build logic, the pattern `artifacts/letter-h` uses); each script builds one part in an empty Fusion document in its print orientation and stops with a named error when a measured number disagrees with the geometry module. The T1 test pieces are the same scripts run with overrides.

**Tech Stack:** Python 3 (standard library only), pytest, `fusionhelper.buildkit` / `bundle` / `preflight` / `verify`, Fusion 360 over its MCP port (`artifacts/biscuits/run_fusion.py`, `artifacts/biscuits/ctl.py`).

**Spec:** `docs/superpowers/specs/2026-12-25-sail-lamp-design.md` (approved 2026-12-28). Read sections 5.1 to 5.3, 6 and 7 before starting.

## Scope

The approved design covers three subsystems. This plan is the first.

| Plan | Covers | When |
|---|---|---|
| **This one** | Geometry module, frame, hat, boom, T1 test pieces | Now |
| Base | Deck lid with plinth, hull, posts, transom fittings | After test T3 and with the supply, gland and knob in hand. The spec makes T3 the gate on the base's shape; a failed T3 changes the base to a squarer one |
| Firmware | Sail build target and mapping in the `pixelatedleds` repo, test T2 | Any time; it does not wait for T1 |

The full frame, hat and boom are modelled now. Printing them waits for T1, because T1 may change the pitch, the step, the skin or the band height; each is one value in `spec.json` followed by a regenerate.

What this plan fixes for the base plan (the boom's underside): the tenon slot, the two boom bolts and the mast bolt, at the positions in "Interfaces between parts" below.

## Global Constraints

- Printer: Bambu Lab H2C, 0.4 mm nozzle, build volume 305 x 320 x 325 mm. Every part prints without supports.
- Parts that touch a strip are PETG (Bambu PETG HF).
- CAD follows the repo's `fusion-design` skill (`skills/fusion-design/SKILL.md`): rules R1 to R11, named `snake_case` parameters, no raw coordinates outside fixed-art sketches, preflight exit 0 before anything reaches Fusion, the verification stub last, at most 5 `fusion_mcp_execute` calls per part request, telemetry recorded at the end.
- Each part is built in a new, empty Fusion document, in the orientation it prints in, bed at z = 0. Fusion "Part" documents hold one component: build in the root.
- Never save a Fusion document on your own judgement (R10). After a green verdict, ask the owner to save it under the name the task gives.
- Fusion is one shared instance: Fusion steps run one at a time, never from two agents at once.
- Fusion scripts are committed and pushed in the session that writes them (owner's standing rule). Branch: `sail-lamp`, cut from `main`.
- No dependencies beyond the standard library and pytest. No time or effort estimates in any document.
- Values, verbatim from the spec: `reach(Y) = 112 mm x sin(90 deg x Y / 290 mm) ^ 0.6`; tier pitch 27 mm; mast tip 20 mm; 10 tiers; frame 12 mm deep; arm 6 x 12 mm; strip step 2.5 mm deep x 9.5 mm wide; mast 14 x 12 mm; tenon 14 mm; hat skin 0.8 mm, 16 mm face to face, edge radius 4 mm, 301 mm tall (296 mm sail + 5 mm skirt); dark bands 6 mm; headboard the top 20 mm; boom 243 x 21 x 8 mm with a groove 1.4 mm wide and 5 mm deep.

## Builder's calls made in this plan

The spec leaves these to the builder (section 7). They are decided here so the parts agree with each other.

| Call | Value | Why |
|---|---|---|
| Arm tips | Stop 3.5 mm inside the outline, square | With the spec's 2 mm the tip's corner clears the hat's rounded inner edge by 0.23 mm. 3.5 mm gives 1.7 mm with no chamfers, and 1.4 mm with T1's thickest skin. The frame is 231 mm wide |
| Mast wire channel | 8 mm wide, 9.5 mm deep, from the tenon foot up to the second arm | Same depth as the strip step, so the channel and the steps are one cut and the steps open into the channel for the wires |
| Strip steps | Run from the channel to the arm tip | The break through the mast wall is the wire's way from strip to channel |
| Tenon | 30 mm wide (mast 14 mm) | Room for the bolt beside the channel. It is hidden in the boom |
| Mast bolt | M3 x 12, cuts its own thread in a 2.6 mm pilot hole 11 mm deep, 10 mm forward of the mast centreline, mid-depth | One hole, no insert |
| Boom bolts | Two M3 x 16 into 2.6 mm pilot holes 6 mm deep in the boom's underside, 60 mm either side of the mast | Both fall on the 180 mm plinth |
| Boom ends | Rounded, 6.5 mm radius | Follows the hat's 4 mm edge 2.5 mm out |
| Groove fit | 0.3 mm clear each side of the skirt | Gives the spec's 1.4 mm for a 0.8 mm skin |
| Tenon slot fit | 0.2 mm clear each side | Close fit; T1 tries it. It leaves a wall 0.7 mm thick between the slot and the groove for 30 mm of the boom's length, the thinnest thing in the assembly |
| Dark bands | Start at the bottom of each arm and run up `band_h` | A taller band then hides more of the diode from above, which is what T1 tries |
| Colour changes | Set in the slicer by layer height, from a generated table; the hat is one body | A taller band is then a slicer change, as the spec says |
| T1 slice | The bottom two tiers of the real hat, cut 2 mm above the third arm from the bottom | It stands in the real groove |
| T1 boom | The whole boom, not a short length | The slice is the full width of the sail's foot. The T1 frame's tenon is 8 mm so the boom sits flat without the plinth |

## Coordinates

Sail coordinates, used by the geometry module and every part: `u` along the sail from the mast centreline (side A is -u, side B is +u and is the forward sail), `v` up from the sail's foot (the bottom of the foot rail, which is the top of the boom), `w` through the depth from mid-depth.

| Part | Fusion X | Fusion Y | Fusion Z | On the bed |
|---|---|---|---|---|
| Frame | u | v | w + 6 | Closed side at z = 0, open side at z = 12 |
| Hat | u | w | v + 5 | Skirt's bottom edge |
| Boom | u | w | v + 8 | Underside |

Crossbars are numbered 1 (top arm) to 10, and 11 is the foot rail. Crossbar `i` has its bottom edge at `v = (11 - i) * tier_pitch` and its top edge `arm_h` above that. Its outline length is `reach` at its top edge, and each arm runs from the mast's side to `reach - tip_gap`.

## Interfaces between parts

| Feature | Position (u, w) | Frame | Boom | Base plan |
|---|---|---|---|---|
| Tenon | centred (0, 0) | 30 x 12 mm, 14 mm long | Slot 30.4 x 12.4 mm, through | Slot through the plinth; wire hole in the lid under the channel |
| Mast bolt | (+10, 0) | Pilot 2.6 x 11 mm up from the tenon's foot | none | 3.4 mm hole through the lid |
| Boom bolts | (-60, 0) and (+60, 0) | none | Pilot 2.6 x 6 mm in the underside | 3.4 mm holes through lid and plinth |
| Hat skirt | footprint 238 x 16 mm, corners 4 mm | none | Groove 1.4 x 5 mm | none |

## Review Focus

1. **A T1 result changes the spec** (pitch 6.94, step 4.0 with a 7.5 mm arm, skin 0.6 or 1.0, band 8). Every combination must still pass the buildability check or name what fails. Test in Task 1.
2. **The slicer's layer height is not 0.2 mm.** A colour-change height that is not a whole number of layers must raise, naming the height, and not round silently. Test in Task 1.
3. **The hat must pass over the frame at every height**, including where the skin leans and round the rounded edge, on both sides when side B's arms are taller. Test in Task 1.
4. **The script meets a document that is not empty, or stale globals from an earlier run.** It must stop before creating anything. Test in Task 2.
5. **Fusion's liveness check steps every root parameter at once.** The frame must survive it with no dead parameter. Checked in Task 2's Fusion run.

---

## File Structure

All under `artifacts/sail-lamp/`.

| File | Responsibility |
|---|---|
| `spec.json` | The one design: every number for the sail assembly |
| `sail_geom.py` | Pure geometry: outline, rows, pixel counts, clearances, band table, closed-form expectations, buildability check. No `adsk` |
| `make_sail_lamp.py` | Generator: spec + overrides -> `<name>_author.py` |
| `parts/common_part.py` | Build helpers shared by the three parts |
| `parts/frame_part.py`, `parts/hat_part.py`, `parts/boom_part.py` | Hand-written build logic, one `run()` each. Edit these, never a generated file |
| `<name>_author.py` | Generated, committed. `<name>_author.bundled.py` is not committed |
| `tools/export_3mf.py` | Exports the active document as one 3MF and checks it |
| `tests/test_sail_geom.py`, `tests/test_make.py` | Offline tests |
| `out/` | Logs, renders, 3MF files, `hat_layers.json` |
| `README.md` | How to regenerate, build, export and print; the T1 print sheet |

---

### Task 1: Spec and geometry module

**Confidence:** 95%

**Files:**
- Create: `artifacts/sail-lamp/spec.json`, `artifacts/sail-lamp/sail_geom.py`, `artifacts/sail-lamp/tests/__init__.py`, `artifacts/sail-lamp/tests/test_sail_geom.py`

**Interfaces:**
- Produces (all lengths mm, angles degrees; `spec` is the dict from `load_spec`):
  - `load_spec(path: Path | None = None, overrides: dict | None = None) -> dict`
  - `t1_overrides() -> dict` returns `{"first_row": 9, "tenon_l": 8.0, "arm_h_b": 7.5, "step_d_b": 4.0, "slice_v": 62.0, "mast_bolt": False}`
  - `reach(spec, y: float) -> float` (y below the mast tip, clamped to 0..290)
  - `sail_h(spec) -> float`
  - `rows(spec) -> list[dict]` one per crossbar from `first_row` to 11, keys `i`, `v_bot`, `reach`, `len`, `stepped`
  - `pixels_per_tier(spec) -> list[int]`
  - `lean_deg(spec, y: float) -> float`, `y_45(spec) -> float`
  - `tip_corner_clearance(spec) -> float`, `slide_clearance(spec) -> float`
  - `frame_bbox(spec) -> tuple[float, float, float]`, `hat_bbox(spec) -> tuple[float, float, float]`
  - `outline_pts(spec, n: int = 60) -> list[tuple[float, float]]` right-hand curve as (u, z from the bed), from the cap corner down to the top of the foot rail, spaced closer near the cap
  - `band_table(spec, layer_h: float = 0.2) -> list[tuple[float, float, str]]` (z0, z1, "dark" or "lit") from the bed up
  - `frame_rects(spec) -> dict[str, list[tuple[float, float, float, float]]]` keys `"body"` and `"cut"`, rectangles as (u0, v0, u1, v1)
  - `rect_union_area(rects) -> float`
  - `expect(spec) -> dict[str, float]` keys `frame_body_mm3`, `frame_cut_mm3`, `hat_solid_mm3`, `hat_shell_mm3`, `boom_mm3`
  - `check(spec) -> list[str]` empty when the spec can be built

- [ ] **Step 1: Branch and first commit**

```bash
git switch -c sail-lamp main
git add -- docs/superpowers/specs/2026-12-25-sail-lamp-design.md docs/superpowers/plans/2026-12-28-sail-lamp-sail-assembly.md artifacts/sail-lamp/design
git commit -m "Sail lamp: approved design, design page and sail-assembly plan"
```

- [ ] **Step 2: Write `spec.json`**

```json
{
  "pitch": 16.67, "tiers": 10, "tier_pitch": 27.0, "tip_l": 20.0, "foot_w": 112.0, "curve_exp": 0.6, "margin": 4.0,
  "frame_d": 12.0, "mast_w": 14.0, "chan_w": 8.0, "arm_h": 6.0, "arm_h_b": 6.0, "step_d": 2.5, "step_d_b": 2.5,
  "step_w": 9.5, "tip_gap": 3.5, "tenon_l": 14.0, "tenon_w": 30.0, "first_row": 1,
  "mast_bolt": true, "bolt_u": 10.0, "pilot_d": 2.6, "pilot_l": 11.0,
  "skin": 0.8, "hat_d": 16.0, "edge_r": 4.0, "skirt": 5.0, "band_h": 6.0, "head_h": 20.0, "slice_v": null,
  "boom_l": 243.0, "boom_w": 21.0, "boom_h": 8.0, "boom_r": 6.5, "groove_c": 0.3, "groove_d": 5.0, "slot_c": 0.2,
  "boom_bolt_off": 60.0, "boom_pilot_l": 6.0,
  "bed": [305.0, 320.0, 325.0]
}
```

- [ ] **Step 3: Write the failing tests** in `tests/test_sail_geom.py`

```python
import itertools
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sail_geom as g  # noqa: E402


@pytest.fixture
def spec():
    return g.load_spec()


def test_outline_lengths_match_the_design(spec):
    assert [round(r["reach"], 1) for r in g.rows(spec)] == [
        29.5, 49.0, 63.7, 75.7, 85.6, 93.8, 100.4, 105.5, 109.1, 111.3, 112.0]


def test_rows_sit_on_the_tier_pitch(spec):
    r = g.rows(spec)
    assert [x["v_bot"] for x in r] == [270 - 27 * k for k in range(11)]
    assert [x["stepped"] for x in r] == [False] + [True] * 10
    assert all(abs(x["len"] - (x["reach"] - 3.5)) < 1e-9 for x in r)


def test_pixels_per_tier(spec):
    assert g.pixels_per_tier(spec) == [2, 3, 4, 4, 5, 5, 5, 6, 6, 6]
    dense = g.load_spec(overrides={"pitch": 6.94})
    assert g.pixels_per_tier(dense) == [5, 8, 9, 11, 12, 13, 14, 14, 14, 14]


def test_sizes_fit_the_printer(spec):
    assert g.sail_h(spec) == 296.0
    assert g.frame_bbox(spec) == (231.0, 310.0, 12.0)
    assert g.hat_bbox(spec) == (238.0, 16.0, 301.0)
    assert g.check(spec) == []


def test_outline_lean(spec):
    assert 41.0 < g.lean_deg(spec, 20.0) < 41.6       # top of the lit sail
    assert 14.0 < g.y_45(spec) < 15.3                 # past 45 degrees only inside the headboard
    assert g.lean_deg(spec, 290.0) < 0.01             # upright at the foot


def test_hat_passes_over_the_frame(spec):
    assert g.tip_corner_clearance(spec) >= 1.6
    assert g.slide_clearance(spec) == pytest.approx(1.2)      # the face gap is the tightest
    tight = g.load_spec(overrides={"tip_gap": 2.0})
    assert g.tip_corner_clearance(tight) < 0.3
    assert any("tip" in m for m in g.check(tight))
    assert g.slide_clearance(g.load_spec(overrides=g.t1_overrides())) == pytest.approx(1.2)
    assert g.slide_clearance(g.load_spec(overrides={"skin": 1.0})) == pytest.approx(1.0)


def test_outline_points(spec):
    pts = g.outline_pts(spec)
    assert pts[0] == pytest.approx((7.0, 301.0))
    assert pts[-1] == pytest.approx((119.0, 11.0))
    assert all(a[0] < b[0] and a[1] > b[1] for a, b in zip(pts, pts[1:]))


def test_band_table(spec):
    t = g.band_table(spec)
    dark = [(a, b) for a, b, c in t if c == "dark"]
    assert dark == [(0.0, 11.0)] + [(32.0 + 27 * k, 38.0 + 27 * k) for k in range(9)] + [(275.0, 301.0)]
    assert all(b - a == 21.0 for a, b, c in t if c == "lit")
    tall = g.band_table(g.load_spec(overrides={"band_h": 8.0}))
    assert all(b - a == 19.0 for a, b, c in tall if c == "lit")


def test_band_table_refuses_a_height_between_layers(spec):
    with pytest.raises(ValueError, match="11"):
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
    assert e["frame_body_mm3"] == pytest.approx(g.rect_union_area(fr["body"]) * 12.0)
    assert e["frame_cut_mm3"] == pytest.approx(g.rect_union_area(fr["cut"]) * 9.5)
    assert 85_000 < e["hat_shell_mm3"] < 98_000       # the spec's 115 g at 1.27 g/cm3, near enough


def test_t1_overrides_make_the_test_piece():
    s = g.load_spec(overrides=g.t1_overrides())
    assert [r["i"] for r in g.rows(s)] == [9, 10, 11]
    assert g.frame_bbox(s) == (231.0, 69.5, 12.0)     # 8 tenon + 54 + side B's 7.5 mm arm
    assert g.hat_bbox(s) == (238.0, 16.0, 67.0)
    assert g.check(s) == []


@pytest.mark.parametrize("pitch,step,skin,band", itertools.product(
    (16.67, 6.94), ((2.5, 6.0), (4.0, 7.5)), (0.6, 0.8, 1.0), (6.0, 8.0)))
def test_every_t1_outcome_is_buildable(pitch, step, skin, band):
    s = g.load_spec(overrides={"pitch": pitch, "step_d": step[0], "step_d_b": step[0],
                               "arm_h": step[1], "arm_h_b": step[1], "skin": skin, "band_h": band})
    assert g.check(s) == []


def test_check_names_what_is_wrong(spec):
    assert any("bed" in m for m in g.check(g.load_spec(overrides={"tier_pitch": 30.0})))
    assert any("channel" in m for m in g.check(g.load_spec(overrides={"chan_w": 12.0})))
```

- [ ] **Step 4: Run to see them fail**

Run: `python -m pytest artifacts/sail-lamp/tests -q`
Expected: collection error, `No module named 'sail_geom'`.

- [ ] **Step 5: Implement `sail_geom.py`** to the signatures in Interfaces.

Rules the signatures and tests do not settle:
- Side A (-u) uses `arm_h` and `step_d`; side B (+u) uses `arm_h_b` and `step_d_b`. Both share `v_bot`.
- `frame_rects["body"]`: mast from `v = 0` to the top (`sail_h`, or the top of crossbar `first_row` on its taller side when `first_row > 1`), tenon `tenon_w` wide below `v = 0`, one rectangle per arm per side from the mast's side outward. `["cut"]`: the channel `chan_w` wide from the tenon's foot to the top edge of crossbar `max(first_row, 2)`, and for each stepped crossbar and side a rectangle from the mast centreline to the tip, `step_d` tall, against the crossbar's top edge.
- `tip_corner_clearance`: the gap between an arm tip's corner (at `reach - tip_gap`, `frame_d / 2` from mid-depth) and the hat's inner edge arc (centre `reach - edge_r`, `hat_d / 2 - edge_r` from mid-depth, radius `edge_r - skin`), less the extra horizontal thickness of a leaning skin, `skin / cos(lean) - skin`; the least over all rows.
- `slide_clearance`: the least of the face gap `(hat_d - frame_d) / 2 - skin` and `tip_corner_clearance`.
- `band_table`: dark from the bed to the top of the foot rail's band; for each arm, dark from `skirt + v_bot` up `band_h`; the top arm's band joins the headboard, dark to the top. A slice's table stops at `skirt + slice_v`. Every boundary must be a whole number of `layer_h` within 1e-6, else `ValueError` naming the height.
- `expect["hat_solid_mm3"]`: outline area times `hat_d`, less the fillet loss `(1 - pi/4) * edge_r^2` along both face perimeters (two curves, two 11 mm straights and the cap, each face). `["hat_shell_mm3"]`: `skin` times the outer surface area (two faces, plus the edge strip of length perimeter and width `hat_d`, less the open bottom). `["boom_mm3"]`: box less corner rounding, groove ring, slot and two pilot holes.
- `check`: frame and hat inside `bed` (frame may lie either way round); `tip_corner_clearance >= 1.2` ("tip"); `slide_clearance >= 1.0`; channel leaves at least 2 mm of mast wall each side ("channel"); `step_d` leaves at least 2 mm of arm under it; `step_w < frame_d - 2`; tenon slot inside the groove's island with at least 0.6 mm of wall; pilot hole at least 3 mm from the channel and the tenon's edge; at least 15 mm of lit band.

- [ ] **Step 6: Run the tests**

Run: `python -m pytest artifacts/sail-lamp/tests -q`
Expected: all pass.

- [ ] **Step 7: Commit**

```bash
git add -- artifacts/sail-lamp/spec.json artifacts/sail-lamp/sail_geom.py artifacts/sail-lamp/tests
git commit -m "Sail lamp: spec and geometry module with offline checks"
```

---

### Task 2: Generator, shared build helpers and the frame

**Confidence:** 85% (24 constrained rectangles in one sketch and a liveness run over about 26 parameters have not been tried at this size in this repo)

**Files:**
- Create: `artifacts/sail-lamp/make_sail_lamp.py`, `artifacts/sail-lamp/parts/common_part.py`, `artifacts/sail-lamp/parts/frame_part.py`, `artifacts/sail-lamp/tools/export_3mf.py`, `artifacts/sail-lamp/tests/test_make.py`, `artifacts/sail-lamp/README.md`
- Generated: `artifacts/sail-lamp/frame_author.py`, `artifacts/sail-lamp/t1_frame_author.py`
- Modify: `.gitignore` (add `artifacts/sail-lamp/*.bundled.py`)

**Interfaces:**
- Consumes: Task 1's `load_spec`, `t1_overrides`, `rows`, `frame_rects`, `expect`, `check`, `frame_bbox`.
- Produces:
  - Command `python artifacts/sail-lamp/make_sail_lamp.py <frame|hat|boom> [--t1] [--set key=value ...] [--name NAME]`. Writes `artifacts/sail-lamp/<NAME>_author.py`; `NAME` defaults to the part, or `t1_<part>` with `--t1`. Exits 1 and prints `check()`'s messages when the spec cannot be built.
  - `make_sail_lamp.render(part: str, spec: dict, name: str) -> str` returns the script text: a docstring naming the spec values and saying the file is generated; `FH_ATTEMPT = 1`; `FH_OPTS`; `INTERFERENCE_ALLOWED = []`; `CLEARANCES = []`; `EXPECT_DEAD = []`; `SPEC`; `PARAMS`; the part's tables; `EXPECT` (the part's entries from `expect(spec)` plus `bbox_mm` and the part's other checked numbers); then the text of `parts/common_part.py`, which starts with `import adsk.core`, and `parts/<part>_part.py`. Spec values are written with `%g` (`"9.5 mm"`), generated lengths with `%.4f`.
  - `parts/common_part.py`, used by all three parts:
    - `add_params(ctx, params) -> None` raises `RuntimeError("parameter <name> already exists; document not clean")` before adding anything
    - `mm3(body) -> float`, `bbox_mm(body) -> tuple[float, float, float]`
    - `expect_close(name: str, got: float, want: float, rel: float) -> None` raises `RuntimeError("FH check <name>: got <got> want <want>")`
    - `fix_all(sk) -> None` fixes every curve and every sketch point of a fixed-art sketch
    - `downward_faces(body, z_min_mm: float, z_max_mm: float) -> list` faces with a sampled normal below -0.7075 in z between the two heights, bed faces excluded
    - `report(name: str, **numbers) -> None` prints one `FH_RESULT {json}` line
  - `tools/export_3mf.py <out.3mf>` exports every body of the active document as one 3MF and fails unless mesh volume is within 0.5% of the bodies' volume. Start from `git show ccr-6dfaeac5-2e8oos:artifacts/letter-h/tools/export_3mf.py`.

Fusion parameters for the frame (`PARAMS`, in this order; generated rows are marked):

| Name | Expression | Note |
|---|---|---|
| `frame_d` | `12 mm` | |
| `mast_w` | `14 mm` | |
| `chan_w` | `8 mm` | |
| `step_w` | `9.5 mm` | depth of the one cut, from the open side |
| `arm_h`, `arm_h_b` | `6 mm` | side A, side B |
| `step_d`, `step_d_b` | `2.5 mm` | side A, side B |
| `tier_pitch` | `27 mm` | |
| `tip_l` | `20 mm` | |
| `tenon_l` | `14 mm` | |
| `tenon_w` | `30 mm` | |
| `bolt_u`, `pilot_d`, `pilot_l` | `10 mm`, `2.6 mm`, `11 mm` | only when `mast_bolt` |
| `len_01` .. `len_11` | generated | arm length from the mast's side; regenerate, do not edit |

Every position is an expression of these: crossbar `i`'s bottom edge is `(11 - i) * tier_pitch`; the mast's top is `10 * tier_pitch + arm_h + tip_l`.

- [ ] **Step 1: Write the failing tests** in `tests/test_make.py`

```python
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
```

(`main(argv) -> int` takes `--out-dir` for tests; it defaults to `artifacts/sail-lamp`.)

- [ ] **Step 2: Run to see them fail**

Run: `python -m pytest artifacts/sail-lamp/tests/test_make.py -q`
Expected: `No module named 'make_sail_lamp'`.

- [ ] **Step 3: Implement `make_sail_lamp.py`, `parts/common_part.py` and `parts/frame_part.py`**

`frame_part.run` builds, in this order, with `BuildCtx` from the kit:
1. `add_params`.
2. One sketch on the XY plane with the 24 body rectangles from `ctx.bound_rect2`, every size and position an expression of the parameters. Extrude all profiles `frame_d` upward as one new body. `expect_close("frame_body", mm3, EXPECT["frame_body_mm3"], 0.002)`; exactly one body.
3. A construction plane `open_side` at `frame_d`. One sketch on it with the channel and the strip-step rectangles. `ctx.blind_cut` of `step_w` into the body. `expect_close("frame_cut", removed, EXPECT["frame_cut_mm3"], 0.002)`.
4. When `mast_bolt`: a circle `pilot_d` on the tenon's foot face at `(bolt_u, frame_d / 2)`, cut `pilot_l` into the tenon. Volume removed within 2% of the cylinder.
5. `bbox_mm` equals `EXPECT["bbox_mm"]` within 0.05 mm. `downward_faces(body, 0.1, 12.0)` must be empty apart from the pilot hole's bore. `report("frame", ...)`.

`FH_OPTS = {"max_bodies": 1, "force_liveness": False, "liveness_budget_s": 300}`.

- [ ] **Step 4: Run the offline tests**

Run: `python -m pytest artifacts/sail-lamp/tests -q`
Expected: all pass.

- [ ] **Step 5: Generate, bundle and gate the full frame** (three separate commands; check each exit code)

```bash
python artifacts/sail-lamp/make_sail_lamp.py frame
python -m fusionhelper.bundle artifacts/sail-lamp/frame_author.py
python -m fusionhelper.preflight artifacts/sail-lamp/frame_author.bundled.py; echo "exit=$?"
```
Expected: `exit=0`. Exit 1: fix `parts/frame_part.py` and regenerate (at most 3 rounds). Exit 3: fix the machine, not the script.

- [ ] **Step 6: Build it in Fusion**

```bash
python artifacts/biscuits/ctl.py newdoc
python artifacts/biscuits/run_fusion.py artifacts/sail-lamp/frame_author.bundled.py
```
Expected: `SUCCESS True`, an `FH_RESULT` line with bbox `231 x 310 x 12`, and an `FH_VERDICT1` line whose status is `pass` or `pass_partial` with constraints, timeline and liveness passing and no `param.dead`. Anything else: the skill's repair loop.

- [ ] **Step 7: Render, export, ask the owner to save**

```bash
mkdir -p artifacts/sail-lamp/out
python artifacts/biscuits/ctl.py shot artifacts/sail-lamp/out/frame.png
python artifacts/sail-lamp/tools/export_3mf.py artifacts/sail-lamp/out/frame.3mf
cp artifacts/sail-lamp/frame_author.bundled.log artifacts/sail-lamp/out/frame.log
```
Read the render and show it to the owner. Ask them to save the document as `sail_frame`.

- [ ] **Step 8: The T1 frame stub** — repeat steps 5 to 7 with `python artifacts/sail-lamp/make_sail_lamp.py frame --t1`, name `t1_frame`, expected bbox `231 x 69.5 x 12`, saved as `sail_t1_frame`.

- [ ] **Step 9: README, telemetry, commit, push**

README: what the lamp is (one paragraph and a link to the spec), the pipeline, the regenerate/build/export commands, the frame's print orientation (closed side on the bed, open side up, white PETG, no supports), status with date.

```bash
python -m fusionhelper.telemetry record --script artifacts/sail-lamp/frame_author.py --verdict pass --executes <n> --preflight-attempts <n>
git add -- .gitignore artifacts/sail-lamp
git commit -m "Sail lamp: generator, build helpers and the frame, built in Fusion"
git push -u origin sail-lamp
```

---

### Task 3: The hat

**Confidence:** 65% (a 4 mm fillet round a spline-edged body followed by a 0.8 mm shell is the least proven step; the fallback below is decided in advance)

**Files:**
- Create: `artifacts/sail-lamp/parts/hat_part.py`
- Modify: `artifacts/sail-lamp/make_sail_lamp.py` (hat tables, `out/hat_layers.json`), `artifacts/sail-lamp/tests/test_make.py`, `artifacts/sail-lamp/README.md`
- Generated: `hat_author.py`, `t1_hat_06_author.py`, `t1_hat_08_author.py`, `t1_hat_10_author.py`

**Interfaces:**
- Consumes: `outline_pts`, `hat_bbox`, `expect`, `band_table`, `y_45`; `common_part` helpers; `make_sail_lamp.render`.
- Produces: `make_sail_lamp.py hat` also writes `out/<NAME>_layers.json`: `{"layer_h": 0.2, "changes": [{"z": 11.0, "to": "lit"}, ...]}`, the first filament being dark. With `--layers-only` it writes that file and no script.

Fusion parameters: `hat_d` `16 mm`, `edge_r` `4 mm`, `skin` `0.8 mm`, and for a slice `slice_z` (`skirt + slice_v`, `67 mm`). The outline is fixed art (`OUTLINE`, from `outline_pts`): changing the curve means changing the spec and regenerating.

- [ ] **Step 1: Add the failing tests** to `tests/test_make.py`

```python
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
```

Also add `"hat"` to the `parametrize` list of `test_generated_script_is_whole`.

- [ ] **Step 2: Run to see them fail**

Run: `python -m pytest artifacts/sail-lamp/tests/test_make.py -q`
Expected: the hat tests fail (no hat part).

- [ ] **Step 3: Implement `parts/hat_part.py` and the generator's hat tables**

`hat_part.run` builds:
1. `add_params`.
2. One sketch on the XZ plane (map every point with `sketch.modelToSketchSpace`; never assume the plane's axes, R6): a fitted spline through `OUTLINE`, its mirror in u, a cap line between the two top points, a vertical line from each curve's foot to the bed, and the bottom line. `fix_all`. Exactly one profile.
3. Extrude symmetric, whole length `hat_d`, new body.
4. Fillet `edge_r` on the two tangent chains that run round each face's perimeter, bottom edge excluded. Seed each chain with the cap edge on that face, found by a geometric test (R4), tangent chain on. Check the timeline's health after `add()`, not its return. `expect_close("hat_solid", mm3, EXPECT["hat_solid_mm3"], 0.01)`.
5. Shell inward by `skin`, removing the bottom face (the planar face at z = 0). `expect_close("hat_shell", mm3, EXPECT["hat_shell_mm3"], 0.05)`; one body; one open face.
6. For a slice: cut away everything above `slice_z`.
7. `bbox_mm` within 0.05 mm of `EXPECT["bbox_mm"]`; `downward_faces(body, 0.1, EXPECT["no_overhang_below_mm"])` empty. `report("hat", ...)`.

Fallback, if the fillet or the shell fails twice: build the hat as an outer solid less an inner solid. Add `inner_outline_pts(spec, n) -> list[tuple[float, float]]` to `sail_geom.py` (the outline moved inward by `skin` along its normal, with a test that every point is `skin` from the outer curve within 0.01 mm), extrude it `hat_d - 2 * skin`, fillet it `edge_r - skin`, run it 1 mm below the bed, stop it `skin` below the cap, and combine-cut. The checks in 5 to 7 stay as they are.

- [ ] **Step 4: Run the offline tests**

Run: `python -m pytest artifacts/sail-lamp/tests -q`
Expected: all pass.

- [ ] **Step 5: Generate, bundle, gate and build the full hat** as in Task 2 steps 5 to 7, part `hat`. Expected `FH_RESULT` bbox `238 x 16 x 301`, volume within 5% of `EXPECT["hat_shell_mm3"]`. Show the owner two renders: the front, and from below looking into the open bottom. Saved as `sail_hat`. Outputs `out/hat.png`, `out/hat_below.png`, `out/hat.3mf`, `out/hat.log`, `out/hat_layers.json`.

- [ ] **Step 6: The three T1 slices**

```bash
python artifacts/sail-lamp/make_sail_lamp.py hat --t1 --set skin=0.6 --name t1_hat_06
python artifacts/sail-lamp/make_sail_lamp.py hat --t1 --name t1_hat_08
python artifacts/sail-lamp/make_sail_lamp.py hat --t1 --set skin=1.0 --name t1_hat_10
python artifacts/sail-lamp/make_sail_lamp.py hat --t1 --set band_h=8 --name t1_hat_08_band8 --layers-only
```
The last writes only a second layer table for the 0.8 mm slice (`out/t1_hat_08_band8_layers.json`). Bundle, gate, build and export the first three, each in a new document, expected bbox `238 x 16 x 67`. This is four part requests in a row: record telemetry for each.

- [ ] **Step 7: README, commit, push**

README: the hat's print orientation (standing on its skirt, no supports), the two filaments, how to enter `out/hat_layers.json` in the slicer as filament changes by height, and that the top 15 mm of the headboard closes over as short bridges between the two faces (spec assumption 25, untested).

```bash
git add -- artifacts/sail-lamp
git commit -m "Sail lamp: the hat and the T1 slices, built in Fusion"
git push
```

---

### Task 4: The boom and the T1 print sheet

**Confidence:** 88%

**Files:**
- Create: `artifacts/sail-lamp/parts/boom_part.py`
- Modify: `artifacts/sail-lamp/make_sail_lamp.py`, `artifacts/sail-lamp/tests/test_make.py`, `artifacts/sail-lamp/README.md`
- Generated: `boom_author.py`

**Interfaces:**
- Consumes: `expect`, `common_part` helpers, `render`.
- Produces: `out/boom.3mf`, and the README's "T1 print sheet" section.

Fusion parameters: `boom_l` `243 mm`, `boom_w` `21 mm`, `boom_h` `8 mm`, `boom_r` `6.5 mm`, `hat_l` `238 mm`, `hat_d` `16 mm`, `edge_r` `4 mm`, `skin` `0.8 mm`, `groove_c` `0.3 mm`, `groove_d` `5 mm`, `tenon_w` `30 mm`, `frame_d` `12 mm`, `slot_c` `0.2 mm`, `bolt_off` `60 mm`, `pilot_d` `2.6 mm`, `pilot_l` `6 mm`.

- [ ] **Step 1: Add the failing test**

```python
def test_boom_tables_follow_the_spec():
    ns = {}
    exec(m.render("boom", g.load_spec(), "boom").split("import adsk.core")[0], ns)
    p = dict((x[0], x[1]) for x in ns["PARAMS"])
    assert (p["boom_l"], p["boom_w"], p["boom_h"]) == ("243 mm", "21 mm", "8 mm")
    assert (p["groove_c"], p["groove_d"], p["slot_c"]) == ("0.3 mm", "5 mm", "0.2 mm")
    assert ns["EXPECT"]["bbox_mm"] == (243.0, 21.0, 8.0)
    assert ns["EXPECT"]["groove_w_mm"] == pytest.approx(1.4)
```

Also add `"boom"` to the `parametrize` list of `test_generated_script_is_whole`.

- [ ] **Step 2: Run to see it fail**

Run: `python -m pytest artifacts/sail-lamp/tests/test_make.py -q`
Expected: the boom tests fail.

- [ ] **Step 3: Implement `parts/boom_part.py` and the generator's boom tables**

`boom_part.run` builds:
1. `add_params`.
2. A centred rectangle `boom_l` x `boom_w` on XY, extruded `boom_h`; fillet its four upright edges `boom_r`.
3. The groove, without sketch arcs: on a plane at `boom_h`, cut a centred pocket `hat_l + 2 * groove_c` by `hat_d + 2 * groove_c`, `groove_d` deep, and fillet its four upright corner edges `edge_r + groove_c`. Then join an island back up from the pocket's floor, `hat_l - 2 * skin - 2 * groove_c` by `hat_d - 2 * skin - 2 * groove_c`, `groove_d` tall, and fillet its four upright edges `edge_r - skin - groove_c`. Every join and cut gets a volume-delta check.
4. The tenon slot: a centred rectangle `tenon_w + 2 * slot_c` by `frame_d + 2 * slot_c`, cut through.
5. Two pilot holes `pilot_d` at `(-bolt_off, 0)` and `(+bolt_off, 0)`, cut `pilot_l` up from the underside (jittered circles, per the skill).
6. `expect_close("boom", mm3, EXPECT["boom_mm3"], 0.01)`; bbox within 0.05 mm; one body; upright edges selected by geometric test, never by index. `report("boom", ...)`.

- [ ] **Step 4: Run the offline tests**

Run: `python -m pytest artifacts/sail-lamp/tests -q`
Expected: all pass.

- [ ] **Step 5: Generate, bundle, gate, build, render, export** as in Task 2 steps 5 to 7, part `boom`, expected bbox `243 x 21 x 8`, saved as `sail_boom`. Show the owner a render from above with the groove visible.

- [ ] **Step 6: Write the T1 print sheet in the README**

A table of the six prints, each with its file, filament and orientation:

| Print | File | Filament | Orientation |
|---|---|---|---|
| Frame stub | `out/t1_frame.3mf` | White PETG | Closed side down |
| Slice, 0.6 mm skin | `out/t1_hat_06.3mf` | Translucent white and dark, `out/t1_hat_06_layers.json` | Standing on its skirt |
| Slice, 0.8 mm skin | `out/t1_hat_08.3mf` | As above, `out/t1_hat_08_layers.json` | Standing |
| Slice, 0.8 mm skin, 8 mm band | `out/t1_hat_08.3mf` | As above, `out/t1_hat_08_band8_layers.json` | Standing |
| Slice, 1.0 mm skin | `out/t1_hat_10.3mf` | As above, `out/t1_hat_10_layers.json` | Standing |
| Boom | `out/boom.3mf` | Dark | Underside down |

Then: side A of the stub has the 2.5 mm step and side B the 4 mm step in a 7.5 mm arm; fit a 60/m offcut and a 144/m offcut of the same LED package; and the list of what the owner judges, copied from spec section 6 (T1). Then "After T1": which `spec.json` key each result changes (`pitch`, `step_d` and `arm_h` with their `_b` twins, `skin`, `band_h`, `groove_c`, `slot_c`), followed by the regenerate and rebuild commands.

- [ ] **Step 7: Final checks, telemetry, commit, push**

```bash
python -m pytest artifacts/sail-lamp/tests -q
python -m fusionhelper.telemetry record --script artifacts/sail-lamp/boom_author.py --verdict pass --executes <n> --preflight-attempts <n>
python -m fusionhelper.telemetry summary
git add -- artifacts/sail-lamp
git commit -m "Sail lamp: the boom and the T1 print sheet"
git push
```
Expected: tests pass; the README's status section says, with the date, which parts are built in Fusion, that nothing has been printed, and that the base and the firmware have their own plans still to write.
