# Sail Lamp: 11 mm Strip Seat and Wire Grooves Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give every strip arm an 11 mm seat and a wire groove from its tip back to the mast, and rebuild the frame, hat, boom, deck, test pieces and the assembled lamp to the figures that follow from it.

**Architecture:** Unchanged: `spec.json` holds every number, `sail_geom.py` / `hull_geom.py` / `lamp_geom.py` turn it into tables, checks and expected volumes, `make_sail_lamp.py` writes one Fusion script per part, and each script checks what it built. This plan changes figures in the spec, adds one new cut stage to the frame (the grooves), and rebuilds what the figures touch. The hull is not rebuilt.

**Tech Stack:** Python 3 (standard library only), pytest, `fusionhelper.buildkit` / `bundle` / `preflight` / `verify`, Fusion 360 over its MCP port (`artifacts/sail-lamp/tools/session.py`, `export_3mf.py`, `export_smt.py`).

**Spec:** `docs/superpowers/specs/2026-12-25-sail-lamp-design.md`, section 5.7 (approved by the owner on 2026-12-30) and assumptions 44 to 47. Where 5.7 differs from the rest of that document, 5.7 stands.

## Global Constraints

- Printer: Bambu Lab H2C, 0.4 mm nozzle, build volume 305 x 320 x 325 mm, two nozzles. Every part prints without supports: no face leans past 45 degrees from upright.
- Materials: black PETG HF for the frame, the boom and the hat's bands; translucent clear PETG for the hat; white PETG HF for the hull and deck.
- CAD follows the `fusion-design` skill: rules R1 to R11, named `snake_case` parameters, preflight exit 0 before anything reaches Fusion, the verification stub last (the bundler appends it), at most 5 executes per part. Generate, bundle, gate and run are separate commands; check each exit code; never gate through a pipe.
- Each part is built in a new, empty Fusion document (`session.py newdoc`), in the orientation it prints in, bed at z = 0.
- Never save or close a Fusion document. Report which open document is the new build and the name it should be saved under; the owner saves it and closes the ones it supersedes.
- Fusion is one shared instance: Fusion steps run one at a time, never from two agents at once.
- Edit `spec.json`, `*_geom.py`, `make_sail_lamp.py` and `parts/*.py`; never a generated `*_author.py`. `tests/baseline_spec.json` is kept identical to `spec.json` in this plan: the design itself is what changes.
- `test_committed_script_is_what_the_generator_writes` must pass at every commit. After any change to `spec.json`, a geometry module, the generator, a `parts/` file or a log in `out/`, run `python artifacts/sail-lamp/make_sail_lamp.py all` and commit what it writes.
- After a part is built, copy its `<name>_author.bundled.log` to `out/<name>.log`. The lamp's script takes each part's expected volume from there.
- Scripts are committed and pushed in the session that writes them. Branch: `sail-lamp`. Run every command from the repository root, `C:\Users\gethi\sources\fusionhelper`.
- No time or effort estimates in any document.
- Values, verbatim from spec 5.7: strip seat (`step_w`) 11 mm; frame depth (`frame_d`) 13.5 mm, the 2.5 mm lip on the closed side stays; arm and foot rail height (`arm_h`) 7 mm; wire groove 2.0 mm tall and 2.5 mm deep in the open-side face of every arm and foot rail that carries a strip (20 in all), 1.25 mm of arm above it and below it, from the mast's wire notch to the arm's tip; the wall between the seat and the groove cut away for the last 5 mm of the arm; dark bands (`band_h`) 7 mm, lit band 20 mm; mast wire channel and the lid's wire hole 8 x 11 mm; hat depth (`hat_d`) 17.5 mm; boom and plinth width 22.5 mm; plinth length 176 mm, 2 mm off each end; tenon slot 13.9 mm across the sail; frame 230 x 308 x 13.5 mm; hat 302 mm tall; lamp 357 mm tall; hull unchanged.

## Builder's calls made in this plan

Spec 5.7 leaves the groove's exact form to the builder; the test piece must follow the new section. Decided here so the parts agree.

| Call | Value | Why |
|---|---|---|
| Spec keys for the groove | `run_h` 2.0 (its height up the arm), `run_d` 2.5 (its depth from the open side), `run_up` 1.25 (arm left under it), `run_cross` 5.0 (length of the crossing at the tip) | One value, stated once |
| Crossing at the tip | A rectangular cut `run_d` deep through the wall between groove and seat, for the last `run_cross` of the arm. The groove is open at the arm's tip | Simplest thing that lets the wire drop from the strip's end into the groove |
| Mast end of the groove | It ends at the mast's side, where the wire notch (4 mm deep, as tall as the arm) begins. The notch is not changed | The groove is shallower than the notch, so it opens into it |
| Plinth | `plinth_l` 176, `plinth_aft` 98: from 98 mm aft of the mast to 78 mm forward | "2 mm off each end" |
| Wire hole in the lid | `wire_hole` [8, 11], `wire_off` stays 1.25 | It lies exactly under the channel: 13.5 / 2 - 11 / 2 = 1.25 towards the open side |
| T1 side B | `arm_h_b` 8.5 with the 4 mm step (was 7.5) | Still 1.5 mm taller than side A, and the same 4.5 mm of arm under the seat to hold the groove |
| T1 slice height | `slice_v` 63.0, so a slice is 68 mm tall (was 62.0 and 67) | 2 mm above side A's arm, as before |
| T1 band variant | `t1_hat_08_band9`, `band_h=9`, replaces `t1_hat_08_band8` | The variant exists to cover side B's taller arm; 9 mm covers 8.5 |
| After T1, "4 mm step chosen" | `arm_h` and `arm_h_b` 8.5, `band_h` 9.0 | Follows from the two rows above |

## Coordinates

Sail: u along the sail from the mast centreline (side A is -u, side B is +u), v up from the sail's foot. Frame document: X = u, Y up the mast with the mast's top at Y = 0 (everything at negative Y), Z through the depth, closed side on the bed at Z = 0, open side up at Z = `frame_d`. A strip step is cut `step_w` deep from the open side out of the top `step_d` of an arm, so the seat is `arm_h - step_d` above the arm's bottom edge. The groove is cut `run_d` deep from the open side, between `run_up` and `run_up + run_h` above the arm's bottom edge.

## Interfaces between tasks

| From | To | Interface |
|---|---|---|
| Task 1 | all | `spec.json` figures; `sail_geom.t1_overrides()`; build name `t1_hat_08_band9` |
| Task 2 | Task 5 | `sail_geom.frame_rects(spec)["run"]`, `sail_geom.expect(spec)["frame_run_mm3"]`; the open `frame` document; `out/frame.log` |
| Task 3 | Task 5 | the open `hat` document (21 bodies, `band_01` ... `sail_10`); `out/hat.log` |
| Task 4 | Task 5 | the open `boom` and `deck` documents; `out/boom.log`, `out/deck.log` |
| existing | Task 5 | the open `hull` document (the last one listed that holds `hull_under` and `hull_topsides`); `out/hull.log` |

## Review Focus

1. A groove that stops short of the wire notch, or is deeper than it: the wire could not pass from the groove into the mast. Expected: every groove's inner end is at the mast's side and `run_d` is no more than `notch_w`. Pinned in Task 2.
2. The test stub's side B (deeper step) left with no arm above the groove. Expected: `check()` refuses it by name; the stub's taller arm passes. Pinned in Task 2.
3. The lid's wire hole no longer under the mast's channel once the channel is 11 mm deep: the wires would have to bend round the lid. Expected: the hole's two edges across the sail are the channel's. Pinned in Task 1.
4. An old part left in the assembled lamp. Expected: the lamp's script stops, because each part's volume is compared with its new log and each part's height with the new figures. Exercised in Task 5, step 2.
5. Colour changes that fall between layers with the 7 mm and 9 mm bands. Expected: the generator refuses, naming the height. Pinned in Task 1.

## File Structure

| File | Change |
|---|---|
| `artifacts/sail-lamp/spec.json`, `tests/baseline_spec.json` | New figures (Task 1); four `run_*` keys (Task 2) |
| `artifacts/sail-lamp/sail_geom.py` | `t1_overrides` (Task 1); `frame_rects` gains `"run"`, `expect` gains `frame_run_mm3`, `check` gains the groove's rules (Task 2) |
| `artifacts/sail-lamp/make_sail_lamp.py` | `BUILDS` renames the band variant (Task 1); `frame_tables` gains four parameters and four tables (Task 2) |
| `artifacts/sail-lamp/parts/frame_part.py` | One new stage: the wire runs (Task 2) |
| `artifacts/sail-lamp/tests/*.py` | Pinned figures (Task 1); the groove's tests (Task 2) |
| `artifacts/sail-lamp/*_author.py`, `*_author.bundled.py`, `out/*` | Regenerated and rebuilt |
| `artifacts/sail-lamp/README.md`, the spec | Figures brought into line, part by part, then swept (Task 5) |

`hull_geom.py`, `lamp_geom.py` and the other `parts/*.py` files need no change: they read the spec.

---

### Task 1: The new figures

**Confidence:** 90% (figures only; every one was run through the three `check()` functions on 2026-12-30)

**Files:**
- Modify: `artifacts/sail-lamp/spec.json`, `artifacts/sail-lamp/tests/baseline_spec.json`, `artifacts/sail-lamp/sail_geom.py` (`t1_overrides` and its docstring), `artifacts/sail-lamp/make_sail_lamp.py` (`BUILDS`), all four test files, `artifacts/sail-lamp/README.md` ("T1 print sheet", "After T1")
- Regenerate: every `*_author.py` and `out/*_layers.json`
- Delete (`git rm`): `t1_hat_08_band8_author.py`, `t1_hat_08_band8_author.bundled.py`, `t1_hat_08_band8_author.bundled.log`, `out/t1_hat_08_band8.3mf`, `out/t1_hat_08_band8.log`, `out/t1_hat_08_band8.png`, `out/t1_hat_08_band8_layers.json`

**Interfaces:**
- Produces: the spec values below; `t1_overrides() == {"first_row": 9, "tenon_l": 8.0, "arm_h_b": 8.5, "step_d_b": 4.0, "slice_v": 63.0, "mast_bolt": False}`; `BUILDS` entry `("t1_hat_08_band9", ["hat", "--t1", "--set", "band_h=9"])` in the place of the band8 one.

New values, in both spec files: `frame_d` 13.5, `step_w` 11.0, `arm_h` 7.0, `arm_h_b` 7.0, `band_h` 7.0, `hat_d` 17.5, `boom_w` 22.5, `plinth_w` 22.5, `plinth_l` 176.0, `plinth_aft` 98.0, `wire_hole` [8.0, 11.0].

- [ ] **Step 1: Change the pinned figures in the tests** to the values below, and add the two new tests. Every other assertion stays as it is.

| Test | Was | Now |
|---|---|---|
| `test_sail_geom::test_sizes_fit_the_printer` | `296.0`; `(230.0, 307.0, 12.0)`; `(238.0, 16.0, 301.0)` | `297.0`; `(230.0, 308.0, 13.5)`; `(238.0, 17.5, 302.0)` |
| `test_outline_points` | `(7.0, 301.0)`, `(119.0, 11.0)` | `(7.0, 302.0)`, `(119.0, 12.0)` |
| `test_band_table` | `(0.0, 11.0)`, `(32.0 + 27 * k, 38.0 + 27 * k)`, `(275.0, 301.0)`; lit `21.0`; `band_h` 8.0 gives `19.0` | `(0.0, 12.0)`, `(32.0 + 27 * k, 39.0 + 27 * k)`, `(275.0, 302.0)`; lit `20.0`; `band_h` 9.0 gives `18.0` |
| `test_band_table_refuses_a_height_between_layers` | `match="11"` | `match="39"` (12 and 32 are whole numbers of 0.16 mm layers; 39 is the first that is not) |
| `test_frame_rects_and_expectations` | `* 12.0`, `* 9.5` | `* 13.5`, `* 11.0` |
| `test_t1_overrides_make_the_test_piece` | `(230.0, 69.5, 12.0)`, `(238.0, 16.0, 67.0)` | `(230.0, 70.5, 13.5)`, `(238.0, 17.5, 68.0)`; comment "8 tenon + 54 + side B's 8.5 mm arm" |
| `test_every_t1_outcome_is_buildable` | steps `((2.5, 6.0), (4.0, 7.5))`, bands `(6.0, 8.0)` | `((2.5, 7.0), (4.0, 8.5))`, `(7.0, 9.0)` |
| `test_mast_keeps_its_walls_at_every_arm` | `6.0`; `20 * 3.0 * 6.0 * 4.0`; `[6.0, 7.5]`; `notch_w` 7.0 is refused | `7.0`; `20 * 3.0 * 7.0 * 4.0`; `[7.0, 8.5]`; `notch_w` 8.0 is refused (7.0 now leaves 6.5 mm of wall, which passes) |
| `test_boom_stage_volumes_add_up` | `30.4 * 12.4 * 8.0` | `30.4 * 13.9 * 8.0` |
| `test_hull_geom::test_expected_volumes` | `180 * 21 * 6` | `176 * 22.5 * 6` |
| `test_lamp_geom::test_hat_stands_in_the_groove_turned_with_the_sail` | `(100.0, 0.0, 301.0)` to z `356.0` | `(100.0, 0.0, 302.0)` to z `357.0` |
| `test_lamp_geom::test_frame_stands_on_the_deck_with_its_open_side_to_starboard` | points `(0.0, -307.0, 6.0)`, `(0.0, 0.0, 6.0)` to `353.0`, `(0.0, -100.0, 12.0)` to `145 - 6 * sin`, `-6 * cos`; `(10.0, -307.0, 6.0)` | `(0.0, -308.0, 6.75)`, `(0.0, 0.0, 6.75)` to `354.0`, `(0.0, -100.0, 13.5)` to `145 - 6.75 * sin`, `-6.75 * cos`; `(10.0, -308.0, 6.75)` |
| `test_lamp_geom::test_lamp_height` | `356.0` | `357.0` |
| `test_lamp_geom::test_every_bolt_joins_two_parts_where_they_meet` | `(10.0, -307.0, 6.0)` | `(10.0, -308.0, 6.75)` |
| `test_make::test_frame_tables_follow_the_spec` | `(230.0, 307.0, 12.0)` | `(230.0, 308.0, 13.5)` |
| `test_make::test_t1_frame_has_three_rows_and_no_bolt` | `"7.5 mm"` | `"8.5 mm"` |
| `test_make::test_hat_tables_follow_the_spec` | `(7.0, 301.0)`, `(119.0, 11.0)`, `(238.0, 16.0, 301.0)`, `281.0` | `(7.0, 302.0)`, `(119.0, 12.0)`, `(238.0, 17.5, 302.0)`, `282.0` |
| `test_make::test_hat_carries_its_bands_to_cut_into_bodies` | `(0.0, 11.0, "dark")`, `(275.0, 301.0, "dark")` | `(0.0, 12.0, "dark")`, `(275.0, 302.0, "dark")` |
| `test_make::test_the_8_mm_band_slice_is_a_model_of_its_own` | name `t1_hat_08_band8`; `(32.0, 40.0, "dark")`; last `(59.0, 67.0, "dark")` | renamed `test_the_9_mm_band_slice_is_a_model_of_its_own`; name `t1_hat_08_band9`; `(32.0, 41.0, "dark")`; last `(59.0, 68.0, "dark")` |
| `test_make::test_hat_slice_and_layer_file` | `'("slice_z", "67 mm"'`; `[11.0, 32.0, 38.0, 59.0, 65.0]` | `'("slice_z", "68 mm"'`; `[12.0, 32.0, 39.0, 59.0, 66.0]` |
| `test_make::test_boom_tables_follow_the_spec` | `"21 mm"`, `(243.0, 21.0, 8.0)` | `"22.5 mm"`, `(243.0, 22.5, 8.0)` |
| `test_make::test_lamp_tables_place_every_part` | `353.0`, `356.0` | `354.0`, `357.0` |
| `test_make::test_all_writes_every_script_and_layer_table` | `t1_hat_08_band8_author.py`, `t1_hat_08_band8_layers.json` | `t1_hat_08_band9_author.py`, `t1_hat_08_band9_layers.json` |
| `test_make::test_layer_height_is_the_slicers_not_always_a_fifth_of_a_millimetre` | `{"z": 11.0, "to": "lit"}`; `"11 mm is not a whole number of 0.12 mm layers"` | `{"z": 12.0, "to": "lit"}`; `"32 mm is not a whole number of 0.12 mm layers"` |

New, in `tests/test_sail_geom.py`:

```python
def test_strip_seat_is_11_mm_with_the_lip_kept(spec):
    assert spec["step_w"] == 11.0                             # the owner's figure, 2026-12-30
    assert spec["frame_d"] - spec["step_w"] == 2.5            # the lip on the closed side
    assert (spec["hat_d"] - spec["frame_d"]) / 2 - spec["skin"] == pytest.approx(1.2)
```

New, in `tests/test_hull_geom.py` (Review Focus 3):

```python
def test_wire_hole_lies_under_the_mast_channel(spec):
    # across the sail the channel runs from the frame's open face to step_w in from it
    along, across = spec["wire_hole"]
    open_face = -spec["frame_d"] / 2
    assert along == spec["chan_w"]
    assert -across / 2 - spec["wire_off"] == pytest.approx(open_face)
    assert across / 2 - spec["wire_off"] == pytest.approx(open_face + spec["step_w"])
```

- [ ] **Step 2: Run the tests and watch them fail**

Run: `python -m pytest artifacts/sail-lamp/tests -q`
Expected: the tests listed above fail, the two new ones among them (the wire-hole test on `9.5`), and none elsewhere. The hat-placement test is the exception: it is arithmetic that holds for either height, so it passes before and after.

- [ ] **Step 3: Change the two spec files, `t1_overrides` and `BUILDS`**, then `git rm` the seven band8 files.

- [ ] **Step 4: Regenerate everything**

Run: `python artifacts/sail-lamp/make_sail_lamp.py all`
Expected: exit 0; it writes eleven scripts, among them `t1_hat_08_band9_author.py`, and five layer tables.

- [ ] **Step 5: Run the tests**

Run: `python -m pytest artifacts/sail-lamp/tests -q` then `python -m pytest -q`
Expected: both pass (the repository suite had 131 passed, 13 skipped before this plan).

- [ ] **Step 6: README.** In "T1 print sheet": the fourth row becomes "Slice, 0.8 mm skin, 9 mm band", `out/t1_hat_08_band9.3mf`; side B's arm is 8.5 mm and side A's 7 mm; a 7 mm band leaves 1.5 mm of side B's arm showing, judged with the 9 mm band; "band height: 7 mm against 9 mm". Add two lines to what the owner judges: "whether the return wire lies in the groove and drops into it at the arm's tip" and "whether the slice passes over a wired arm without catching the wire". In "After T1": the 4 mm step row reads `arm_h` and `arm_h_b` to 8.5 and `band_h` to 9.0, now "2.5 in a 7 mm arm"; band height now 7.0.

- [ ] **Step 7: Commit and push**

```bash
git add -A artifacts/sail-lamp
git commit -m "Sail lamp: 11 mm strip seat and the figures that follow from it"
git push
```

---

### Task 2: The wire grooves, and the frame

**Confidence:** 80% (one new cut stage of a kind the frame already has; a cut that lies partly over an earlier cut is how the notches are made)

**Files:**
- Modify: `artifacts/sail-lamp/spec.json`, `tests/baseline_spec.json`, `sail_geom.py`, `make_sail_lamp.py` (`frame_tables`), `parts/frame_part.py`, `tests/test_sail_geom.py`, `tests/test_make.py`, `README.md` ("The frame")
- Regenerate: every `*_author.py`
- Build: `frame`, `t1_frame`

**Interfaces:**
- Consumes: Task 1's figures.
- Produces:
  - spec keys `run_h` 2.0, `run_d` 2.5, `run_up` 1.25, `run_cross` 5.0
  - `sail_geom.MIN_RUN_WALL = 1.2`
  - `sail_geom.frame_rects(spec)["run"]`: rectangles `(u0, v0, u1, v1)` of the material the run cuts remove, two for each side of each stepped row. The groove: from the mast's side to the arm's tip, `v_bot + run_up` to `v_bot + run_up + run_h`. The wall at the tip: the last `run_cross` of the arm, from the groove's top to the seat (`v_bot + arm_h - step_d` on side A, `arm_h_b` and `step_d_b` on side B)
  - `sail_geom.expect(spec)["frame_run_mm3"]`: `rect_union_area(run) * run_d`
  - generated frame tables `RUN_A_RECTS`, `RUN_B_RECTS`, `CROSS_A_RECTS`, `CROSS_B_RECTS` (each `(cx, hx, cy, hy)` expressions, as the other frame tables), parameters `run_h`, `run_d`, `run_up`, `run_cross` after `step_d_b`, and `EXPECT["frame_run_mm3"]`
  - `out/frame.3mf`, `out/frame.log`, `out/t1_frame.3mf`, `out/t1_frame.log`, the open `frame` document

- [ ] **Step 1: Write the failing tests.** In `tests/test_sail_geom.py`:

```python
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
```

In `tests/test_make.py`:

```python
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
```

- [ ] **Step 2: Run them and watch them fail**

Run: `python -m pytest artifacts/sail-lamp/tests/test_sail_geom.py artifacts/sail-lamp/tests/test_make.py -q`
Expected: the four new tests fail with `KeyError: 'run'` or `KeyError: 'run_d'`.

- [ ] **Step 3: Add the four keys to both spec files and implement in `sail_geom.py`:** the `"run"` rectangles in `frame_rects`, `frame_run_mm3` in `expect`, `MIN_RUN_WALL`, and these rules in `check` (the tests fix a word or two of each message; write the rest in the style of the others, with the figure):
  - on each side, `run_up` under `MIN_RUN_WALL`, or `arm height - step - run_up - run_h` under `MIN_RUN_WALL`: "wire groove on side A leaves under 1.2 mm of arm above or below it"
  - `run_d` more than `notch_w`: "wire groove is deeper than the wire notch it runs into"
  - `run_up + run_h` more than `band_h`: "wire groove shows above the hat's dark band"
  - `run_cross` not less than the shortest stepped arm: "crossing at the tip is longer than the shortest strip arm"

- [ ] **Step 4: Implement in `make_sail_lamp.frame_tables`.** The groove rectangles take the strip step's centre and half-length along the arm (`scx`, `shx`), with centre `0 mm - ( <down> - run_up - run_h / 2 )` and half-height `run_h / 2`. The crossing rectangles are drawn from the groove's lower edge to the arm's top edge, so that no size is a difference that could reach zero: along the arm, centre `mast_w / 2 + len_NN - run_cross / 2` (negated on side A) and half `run_cross / 2`; up the arm, centre `0 mm - ( <down> - ( arm_h + run_up ) / 2 )` and half `( arm_h - run_up ) / 2` (`arm_h_b` on side B). They overlap the groove and the strip step, which are already cut; the test in step 1 proves that what is left to remove is the wall alone.

- [ ] **Step 5: Add the stage to `parts/frame_part.py`**, after the wire notches and before the pilot hole: four cuts `run_d` deep from the `open_side` plane, one sketch each (`frame_run_a`, `frame_run_b`, `frame_cross_a`, `frame_cross_b`, with `rect_sketch` and `ctx.blind_cut(..., "run_d", [body], "open_cut")` as the notches use), then `expect_close("frame_run", <volume removed by the four>, EXPECT["frame_run_mm3"], 0.002)`. Grooves and crossings are separate sketches because their edges coincide.

- [ ] **Step 6: Regenerate and run the tests**

Run: `python artifacts/sail-lamp/make_sail_lamp.py all`, then `python -m pytest artifacts/sail-lamp/tests -q`, then `python -m pytest -q`
Expected: exit 0; all pass.

- [ ] **Step 7: Build the frame** (one command at a time)

```
python -m fusionhelper.bundle artifacts/sail-lamp/frame_author.py
python -m fusionhelper.preflight artifacts/sail-lamp/frame_author.bundled.py
python artifacts/sail-lamp/tools/session.py newdoc
python artifacts/sail-lamp/tools/session.py run artifacts/sail-lamp/frame_author.bundled.py
```

Expected: preflight exit 0. In the run's output: `FH frame_run` within 0.2% of 8973.27; `FH frame bbox: 230.00 x 308.00 x 13.50 mm`; `FH_RESULT` with `overhangs` 0 and `volume_mm3` about 148075; `FH_VERDICT1` with no failing check. A failure is repaired within the skill's budget (5 executes for the part); the third attempt is a fresh generation, not a patch.

- [ ] **Step 8: Export, picture, log**

```
python artifacts/sail-lamp/tools/export_3mf.py artifacts/sail-lamp/out/frame.3mf
python artifacts/sail-lamp/tools/session.py shot artifacts/sail-lamp/out/frame_iso.png iso
python artifacts/sail-lamp/tools/session.py shot artifacts/sail-lamp/out/frame.png top
```

Copy `frame_author.bundled.log` to `out/frame.log`. Retake `out/frame_foot.png` and `out/frame_top.png` too, and add `out/frame_groove.png`, a picture in which a groove and its crossing at an arm's tip can be seen: the owner reviews the drawing by picture. A short session script that only sets the camera and saves an image is allowed; nothing that changes the document. If a close-up cannot be had, take the nearest view and make the README's caption say what the picture shows.

- [ ] **Step 9: Build the test stub** the same way: `t1_frame_author.py`, a new document, `out/t1_frame.3mf`, `out/t1_frame.png` (top), `out/t1_frame.log`. Expected: bbox `230.00 x 70.50 x 13.50`, `overhangs` 0, no failing check.

- [ ] **Step 10: README, "The frame".** 230 x 308 x 13.5 mm and its new volume; channel and steps cut 11 mm deep; the seat 11 mm wide with a 2.5 mm lip; arms 7 mm tall; the notch leaves 9.5 mm of wall under it; a new paragraph on the groove (2.0 x 2.5 mm in the open face of each strip arm, 1.25 mm of arm above and below, from the notch to the tip, the wall cut away for the last 5 mm so the return wire drops in, hidden by the hat's band) with `out/frame_groove.png`; the stub 230 x 70.5 x 13.5 mm, side A a 7 mm arm, side B the 4 mm step in an 8.5 mm arm.

- [ ] **Step 11: Regenerate, test, record telemetry, commit and push**

```bash
python artifacts/sail-lamp/make_sail_lamp.py all
python -m pytest artifacts/sail-lamp/tests -q
python -m fusionhelper.telemetry record --script artifacts/sail-lamp/frame_author.bundled.py --verdict <pass|fail> --executes <n> --preflight-attempts <n> --rules-fired <rules or none>
python -m fusionhelper.telemetry record --script artifacts/sail-lamp/t1_frame_author.bundled.py --verdict <pass|fail> --executes <n> --preflight-attempts <n> --rules-fired <rules or none>
git add -A artifacts/sail-lamp
git commit -m "Sail lamp frame: a wire groove along each strip arm, and the 11 mm seat built"
git push
```

Report: which open documents are the new `frame` and `t1_frame` (save as `sail_frame`, `sail_t1_frame`).

---

### Task 3: The hat and the four test slices

**Confidence:** 85% (the hat's script is unchanged and only its figures move; five builds of it)

**Files:**
- Build: `hat`, `t1_hat_06`, `t1_hat_08`, `t1_hat_10`, `t1_hat_08_band9`
- Modify: `artifacts/sail-lamp/README.md` ("The hat")

**Interfaces:**
- Consumes: Task 1's figures and scripts.
- Produces: `out/hat.3mf`, `out/hat.log`, the open `hat` document; `out/t1_hat_*.3mf`, `.log`, `.png`.

- [ ] **Step 1: Build the hat** with the four commands of Task 2 step 7, on `hat_author.py`.

Expected: preflight exit 0; bbox `238.00 x 17.50 x 302.00`; shell volume within the script's own tolerance of 94158 mm3; 21 bodies, `band_01` to `band_11` and `sail_01` to `sail_10`; no failing check.

- [ ] **Step 2: Export, picture, log.** `export_3mf.py artifacts/sail-lamp/out/hat.3mf` (it writes the two parts `hat_clear` and `hat_black` and prints their volumes); `out/hat_iso.png` (iso), `out/hat_front.png` (front), `out/hat_below.png` (below); copy the log to `out/hat.log`.

- [ ] **Step 3: Build the four slices**, each in a new document, each exported to `out/<name>.3mf` with `out/<name>.png` (front) and `out/<name>.log`.

Expected for each: bbox `238.00 x 17.50 x 68.00`, no failing check. Bodies: six for `t1_hat_06`, `t1_hat_08` and `t1_hat_10` (dark 0 to 12, 32 to 39, 59 to 66, the rest clear); five for `t1_hat_08_band9` (dark 0 to 14, 32 to 41, 59 to 68).

- [ ] **Step 4: README, "The hat".** 238 x 17.5 x 302 mm; its measured volume and the two parts' volumes from the export; "Nothing leans past 45 degrees below 287 mm" if the script's report still supports it (it prints the height; use what it prints); slices are the bottom 68 mm; `t1_hat_08_band9` is the 0.8 mm slice with 9 mm bands instead of 7; weights from the measured volumes at 1.27 g/cm3.

- [ ] **Step 5: Regenerate, test, telemetry (one line per build), commit and push**

```bash
python artifacts/sail-lamp/make_sail_lamp.py all
python -m pytest artifacts/sail-lamp/tests -q
git add -A artifacts/sail-lamp
git commit -m "Sail lamp hat: 17.5 mm deep with 7 mm bands, and the test slices to match"
git push
```

Report: which open documents are the new builds (save as `sail_hat`, `sail_t1_hat_06`, `sail_t1_hat_08`, `sail_t1_hat_10`, `sail_t1_hat_08_band9`).

---

### Task 4: The boom and the deck

**Confidence:** 88% (both scripts unchanged; the figures passed `hull_geom.check`)

**Files:**
- Build: `boom`, `deck`
- Modify: `artifacts/sail-lamp/README.md` ("The boom", "The deck", "Fixings and assembly" where a figure is named)

**Interfaces:**
- Consumes: Task 1's figures and scripts.
- Produces: `out/boom.3mf`, `out/boom.log`, `out/deck.3mf`, `out/deck.log`, the open `boom` and `deck` documents.

- [ ] **Step 1: Build the boom** (Task 2 step 7's commands on `boom_author.py`).

Expected: bbox `243.00 x 22.50 x 8.00`; volume within the script's tolerance of 36494 mm3; `FH bolt_off live` in the log; no failing check.

- [ ] **Step 2: Export, picture, log.** `out/boom.3mf`; `out/boom_iso.png` (iso), `out/boom.png` (top), `out/boom_middle.png` retaken as in Task 2 step 8; `out/boom.log`.

- [ ] **Step 3: Build the deck** on `deck_author.py`.

Expected: bbox `266.49 x 74.62 x 10.00` (unchanged); plinth 23760 mm3 before its holes; the slot's and the wire hole's corners as `EXPECT` lists them (the script compares them); `FH boom_bolt_off live` and both post spacings live; no failing check.

- [ ] **Step 4: Export, picture, log.** `out/deck.3mf`; `out/deck_iso.png` (iso), `out/deck_top.png` (top), `out/deck_below.png` (below); `out/deck.log`.

- [ ] **Step 5: README.** Boom: 243 x 22.5 x 8 mm, measured volume and weight, slot 30.4 x 13.9 mm; the wall between slot and groove is still 0.7 mm. Deck: plinth 176 x 22.5 mm from 98 mm aft of the mast to 78 mm forward, slot 30.4 x 13.9 mm, wire hole 8 x 11 mm under the mast channel. Bolt lengths do not change: no height in the bolt stack moved.

- [ ] **Step 6: Regenerate, test, telemetry, commit and push**

```bash
python artifacts/sail-lamp/make_sail_lamp.py all
python -m pytest artifacts/sail-lamp/tests -q
git add -A artifacts/sail-lamp
git commit -m "Sail lamp boom and deck: 22.5 mm wide, slot and wire hole for the 13.5 mm frame"
git push
```

Report: which open documents are the new `boom` and `deck` (save as `sail_boom`, `sail_deck`).

---

### Task 5: The whole lamp again, and the documents brought into line

**Confidence:** 80% (the assembly script is unchanged; the wider boom passes closer to the hull's side near the bow, calculated at about 0.77 mm against a floor of 0.5)

**Files:**
- Build: `lamp`
- Modify: `artifacts/sail-lamp/README.md` ("The whole lamp", "Status", and a sweep), `docs/superpowers/specs/2026-12-25-sail-lamp-design.md`

**Interfaces:**
- Consumes: the open `hull`, `deck`, `boom`, `frame` and `hat` documents and their logs in `out/`.
- Produces: the open lamp document (five components), `out/lamp.log`, `out/lamp_iso.png`, `out/lamp_side.png`, `out/lamp_top.png`, `out/lamp_stern.png`, `out/lamp_bow.png`.

- [ ] **Step 1: Write each part's bodies out** (one command at a time)

```
python artifacts/sail-lamp/tools/export_smt.py hull artifacts/sail-lamp/out/hull.smt
python artifacts/sail-lamp/tools/export_smt.py deck artifacts/sail-lamp/out/deck.smt
python artifacts/sail-lamp/tools/export_smt.py boom artifacts/sail-lamp/out/boom.smt
python artifacts/sail-lamp/tools/export_smt.py frame artifacts/sail-lamp/out/frame.smt
python artifacts/sail-lamp/tools/export_smt.py hat artifacts/sail-lamp/out/hat.smt
```

- [ ] **Step 2: Check that each file is the new part** (Review Focus 4). Each command prints `matching`, `taken` and `volume_mm3`. `taken` must be the last of `matching`, and `volume_mm3` must agree with `volume_mm3` in the last `FH_RESULT` line of `out/<part>.log` to 0.05%. An old document taken by mistake shows here as the old volume; stop and report rather than assemble it.

- [ ] **Step 3: Generate, bundle, gate, build**

```
python artifacts/sail-lamp/make_sail_lamp.py lamp
python -m fusionhelper.bundle artifacts/sail-lamp/lamp_author.py
python -m fusionhelper.preflight artifacts/sail-lamp/lamp_author.bundled.py
python artifacts/sail-lamp/tools/session.py newdoc
python artifacts/sail-lamp/tools/session.py run artifacts/sail-lamp/lamp_author.bundled.py
```

Expected: preflight exit 0. `FH_RESULT` with 26 bodies in the five components `hull` (2), `deck` (1), `boom` (1), `frame` (1), `hat` (21), none at the top level; `bbox_mm` `290.0 x 80.04 x 357.0`; heights: tenon's foot 46, boom's underside 52, hat's foot 55, frame's top 354, hat's top 357; `overlaps: 0 of 325 pairs`; `boom_to_hull_topsides` 0.5 or more (calculated: about 0.77). `FH_VERDICT1` with no failing check (liveness is off for this document).

An overlap, or a boom-to-hull gap under 0.5 mm, is a finding to report with the pair, the volume or distance and the place. Do not add it to `INTERFERENCE_ALLOWED`, do not lower the floor, do not move a part.

- [ ] **Step 4: Pictures and log.** `lamp_iso.png` (iso), `lamp_side.png` (front), `lamp_top.png` (top), `lamp_stern.png` (stern), `lamp_bow.png` (bow); copy `lamp_author.bundled.log` to `out/lamp.log`.

- [ ] **Step 5: README.** "The whole lamp": 290 x 80 x 357 mm, the measured boom-to-hull gap, the date of the interference result. "Status": dated 2026-12-30, what was rebuilt and why (the owner's 11 mm seat and wire grooves), what is and is not verified (nothing printed; the two-part 3MF files not yet loaded in Bambu Studio; the wire's fit in the groove is for T1).

- [ ] **Step 6: Sweep the README and the spec for the old figures.** Search both for: `9.5`, `12 mm`, `12.4`, `307`, `301`, `16 mm`, `x 16 x`, `21 mm`, `x 21`, `180`, `356`, `353`, `6 mm`, `7.5 mm`, `8 mm band`, `band8`, `67 mm`, `120 cm3`. Read each hit and bring the ones that state the current design into line with section 5.7 and with what the builds measured. Leave as they are: section 5.7's "Was" column and its approaches table, dated notes that record what was true on that date, figures that did not change (the boom's 8 mm height, the 6 mm plinth, the 6 mm pilots, M3 x 12), and the plans folder. In the spec, also: section 5.7's status reads built, with the date; section 6's T1 text says 7 mm and 9 mm bands and an 8.5 mm arm on side B; the header's status line names the amendment.

- [ ] **Step 7: Regenerate, test, telemetry, commit and push**

```bash
python artifacts/sail-lamp/make_sail_lamp.py all
python -m pytest -q
python -m fusionhelper.telemetry record --script artifacts/sail-lamp/lamp_author.bundled.py --verdict <pass|fail> --executes <n> --preflight-attempts <n> --rules-fired <rules or none>
git add -A artifacts/sail-lamp docs/superpowers/specs/2026-12-25-sail-lamp-design.md
git commit -m "Sail lamp: the whole lamp assembled again with the grooved frame"
git push
```

Report: which open document is the new lamp (save as `sail_lamp`), and the full list of open documents with which are current and which are superseded, for the owner to save and close.

---

## Not in this plan

- The hull: unchanged, not rebuilt.
- The design page (`artifacts/sail-lamp/design/index.html`): it draws the earlier section and is not redrawn here.
- Stage B of the base (fuse holder, vents, plate), the firmware, and the questions still open with the owner (gland and board sizes, the stern posts, webs under the arm roots).

## Assumptions

| # | Assumption | Basis | If wrong |
|---|---|---|---|
| 1 | "Two wire runs" means one groove on each of a tier's two arms, 20 in all | Spec assumption 44; stated to the owner with the design, which they approved on 2026-12-30 | A second groove per arm: `arm_h` grows again, and with it the bands and the lamp's height |
| 2 | Two wires of about 1.2 mm over their insulation lie in a 2.0 x 2.5 mm groove | Spec assumption 45; no wire measured | `run_h` and `run_d` are two values; a taller groove needs a taller arm (`check()` says so) |
| 3 | A rectangular cut-away 5 mm long is enough for the wire to turn from the strip's end into the groove | Builder's call; spec 5.7 leaves the crossing's shape open | `run_cross` is one value; T1 shows it |
| 4 | The owner wants the T1 pieces redrawn to the new section, with side B's arm at 8.5 mm and the band variant at 9 mm | Spec 5.7: "Test T1's pieces follow the new figures"; the side B and band figures are this plan's calls | Two override values and one build name |
| 5 | Nothing printed so far needs to be kept compatible | The owner has reported no prints | An already printed part of the old section would not fit a new one: the frame is 1.5 mm deeper |
| 6 | The open `hull` document is the current one (7 mm dial hole), and it is the last listed that holds the hull's two bodies | The fix wave's report of 2026-12-30; `export_smt.py` takes the last match and step 2 of Task 5 checks its volume against `out/hull.log` | Rebuild the hull from `hull_author.py` in a new document first |
