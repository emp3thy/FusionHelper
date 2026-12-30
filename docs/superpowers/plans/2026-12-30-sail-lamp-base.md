# Sail Lamp: Hull and Deck (Base, Stage A) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Model the lamp's yacht hull and its detachable deck lid with the plinth in Fusion, from the same spec file as the sail, so the owner can review the whole boat and print it for a fit check.

**Architecture:** As the sail assembly: `spec.json` holds every number, a pure-Python geometry module (`hull_geom.py`) turns it into fixed-art outlines, checks and expected volumes and is tested offline, and `make_sail_lamp.py` writes one Fusion authoring script per part from generated tables plus a hand-written build file. Each script checks what it built against the geometry module and ends with the verification stub. The five parts are then brought together, placed, in one Fusion document (the owner's request, 2026-12-30), where the interference check runs across all of them.

**Tech Stack:** Python 3 (standard library only), pytest, `fusionhelper.buildkit` / `bundle` / `preflight` / `verify`, Fusion 360 over its MCP port (`artifacts/sail-lamp/tools/session.py`, `export_3mf.py`).

**Spec:** `docs/superpowers/specs/2026-12-25-sail-lamp-design.md` (approved 2026-12-28; materials added 2026-12-28). Read section 5.2 part 4 (the base), the fixings rows of 5.1, and sections 6 and 7 before starting.

## Scope

The approved design finalises the base after test T3 (the supply on a base-sized plate) and with the gland, knob and fuse holder in hand. The owner has asked for the deck and hull now (2026-12-30). This plan therefore splits the base:

| Stage | Covers | When |
|---|---|---|
| **A, this plan** | The hull's outer form and shell; the deck lid with its plinth, mast slot, wire hole and bolt holes; the four deck posts; a check that the chosen supply fits; the plug hole, the dial hole and the controller board's pillars (the owner's requests, 2026-12-30, at default sizes); the whole lamp assembled in one Fusion document | Now |
| B, a later plan | The fuse holder, vents, the aluminium plate and how it is fixed, the earth bond, the connector in the mast wires | After T3, with those parts in hand |

Nothing in stage A depends on stage B's parts. If T3 fails, the design falls back to a squarer base of about 150 x 115 x 45 mm for the LRS-100-5; stage A's hull would then be redrawn from a changed `spec.json`, and the deck lid's plinth and holes carry over.

## Global Constraints

- Printer: Bambu Lab H2C, 0.4 mm nozzle, build volume 305 x 320 x 325 mm, two nozzles. Every part prints without supports: no face leans past 45 degrees from upright.
- Materials (owner, 2026-12-28): hull, deck lid and plinth in white Bambu PETG HF.
- CAD follows the `fusion-design` skill: rules R1 to R11, named `snake_case` parameters, fixed-art sketches for outlines that come from the geometry module, preflight exit 0 before anything reaches Fusion, the verification stub last, at most 5 executes per part.
- Each part is built in a new, empty Fusion document, in the orientation it prints in, bed at z = 0, in the root component.
- Never save or close a Fusion document on your own judgement. After a green verdict, ask the owner to save it under the name the task gives. A superseded unsaved document is the owner's to close.
- Fusion is one shared instance: Fusion steps run one at a time.
- Scripts are committed and pushed in the session that writes them. Branch: `sail-lamp`.
- No time or effort estimates in any document.
- Anything the owner must be able to see (a colour boundary, a stripe) is a body in the model, not a slicer note (lesson of 2026-12-30).
- Values, verbatim from the spec: hull about 290 mm long and 80 mm across, 46 mm high at its lowest and 53 mm at the bow; deck outline widest 55% of the way aft from the bow, transom 63% of the beam; flat bottom 78% of the length; sheer lowest a third of the way from the stern, rising 7 mm to the bow and 3.5 mm to the stern; stem and counter rise at 45 degrees and no shallower; waterline 15 mm up; deck flat, set inside the hull, lid about 4 mm thick; plinth 180 x 21 mm, 6 mm tall, from 100 mm aft of the mast to 80 mm forward of it, turned 12 degrees about the mast; supply Mean Well UHP-200A-5, 167 x 55 x 26 mm, between 42 and 209 mm from the stern; fixings M3, none visible.

## Builder's calls made in this plan

The spec leaves these to the builder (section 7) or draws them only on the design page. They are decided here so the parts agree.

| Call | Value | Why |
|---|---|---|
| Hull lines | The design page's formulas (`sheer` and `hullSec`, `artifacts/sail-lamp/design/index.html`), ported to Python: the deck outline `d(X)` and the side profile exactly as drawn | The page's lines are the ones the owner approved |
| Sides | One lean of 5.6 degrees, inward towards the bottom (4.5 mm in over 46 mm, the page's amidships tuck), in place of the page's four-point section | A tapered extrude is one robust feature where a loft through 40 sections is many fragile ones. The page's extra tuck at the ends (up to 10.5 mm) is given up |
| Bottom edge | A 45 degree chamfer 2.5 mm tall, no round | A round that meets the bed overhangs past 45 degrees in its first 1.8 mm |
| Bow | The stem is the page's three-segment line (45.4, 45.1 and 47.3 degrees) | As drawn; all at or above 45 |
| Wall and floor | 2.0 mm, one shell | The supply's lower corners then clear the walls by 0.79 mm at its aft end and 0.82 mm at its forward end, measured across the hull (0.77 and 0.80 mm square to the wall, which is what a measurement in Fusion reads). 2.4 mm leaves about 0.4 |
| Waterline | The hull is cut at 15 mm into `hull_under` and `hull_topsides` | The owner chose white for the base; with two bodies the slicer can take one white or a dark and a white without a rebuild. The spec leaves "two filaments or paint" open |
| Deck lid | 4 mm thick, top at 46 mm (the sheer's lowest point), outline 0.3 mm inside the hull's cavity at the lid's underside. Its ends stop 0.3 mm inside the end walls, from 10.35 to 276.84 mm: aft that is taken at the transom's rim, because the transom leans forward | The cavity widens upward along the sides and at the bow, so the lid drops in. At the stern it leaves a gap to the transom of 1.0 mm at deck level and 1.9 mm at the lid's underside; a closer fit there would need the lid tilted in |
| Lid support | The lid rests on the four posts only | A ledge round the wall would overhang |
| Deck posts | Four, 9 mm across, at 28 and 224 mm from the stern, 14 mm either side of the centreline, floor to 42 mm | Clear of the supply (42 to 209 mm) and of the stage B stern fittings' centreline |
| Deck bolts | M3 x 14 from under the hull: a 6.5 mm bore from the bottom up to 31 mm, then 3.4 mm to the post's top at 42 mm; a 2.6 mm pilot hole 3.4 mm deep in the lid's underside, which the bolt taps for 3 mm | No head shows. The bore's shoulder is cut as a 45 degree cone. A heat-set insert later is one diameter in `spec.json` |
| Mast position | 145 mm from the stern, on the centreline | Amidships, as the page draws it |
| Sail's forward end | The +u end of the frame (the end with the mast bolt) points 12 degrees to starboard of the bow; the frame's open side then faces starboard | Fixes which way the wire hole is offset |
| Holes under the mast | Through the plinth: the tenon slot, 30.4 x 12.4 mm (the boom's). Through the lid under it: a 3.4 mm hole for the mast bolt 10 mm along +u, and a wire hole 8 x 9.5 mm under the mast channel, its centre 1.25 mm towards the open side | The tenon stands on the lid; only the bolt and the wires pass through |
| Boom bolts | Two 3.4 mm holes through plinth and lid, 60 mm either side of the mast along the sail | Match the boom's pilot holes. M3 x 14 leaves 2 mm at the bottom of the 6 mm pilots; the earlier review found M3 x 16 bottoms exactly |
| Supply check | The supply is a 167 x 55 x 26 mm box standing on a 3 mm plate on the floor. `check()` wants 0.75 mm or more to the walls at its lower corners and 5 mm or more under the lid | Stage B decides the real plate; this keeps room for it |

## Coordinates

Hull document: X from the stern (0) to the bow (290), Y to port, Z up from the bed. Deck document: the same X and Y, Z up from the lid's underside on the bed (lid 0 to 4, plinth 4 to 10). The sail axis u passes through the mast at (145, 0) and points 12 degrees from +X towards -Y (starboard); v is square to it, +v to port. The frame's open side is -v.

## Interfaces between parts

| Between | Interface |
|---|---|
| Lid and hull | Lid outline = hull cavity outline at 42 mm, 0.3 mm in; lid underside on four posts at 42 mm; four bolts on the post centres |
| Plinth and boom | Plinth top 180 x 21 mm; tenon slot and two boom bolt holes at the boom's positions (slot centred on the mast, bolts at u = -60 and +60) |
| Lid and frame | Mast bolt hole at u = +10, v = 0; wire hole centred at u = 0, v = -1.25 |
| Hull and supply | Supply bay X 42 to 209, centred, on a 3 mm plate |

## Review Focus

1. The supply does not fit: the walls lean in, so the bay is narrowest at the supply's lower corners at its two ends. Expected: 0.75 mm or more each side.
2. The lid does not drop in or rattles: its outline must come from the cavity at the lid's underside, not at the deck's top. Expected: 0.3 mm gap at 42 mm, a little more at 46 mm.
3. The turned plinth, a post or a bolt hole falls outside the lid, or a post stands under the plinth's bolts or in the supply bay. Expected: every one 1.5 mm or more inside the lid's edge and clear of the others.
4. The wire hole is offset to the wrong side of the mast, or the mast bolt hole is at the wrong end, because the sail is turned and the frame is not symmetric. Expected: positions as in "Coordinates", checked by measurement in the deck script.
5. An end of the hull overhangs past 45 degrees once the lean and the chamfer are applied, or the hull does not fit the bed. Expected: no downward face steeper than 45 degrees; 290 mm on the 305 mm axis.

Tests for 1 to 3 and 5 belong to Task 1; the in-script measurements for 2, 4 and 5 to Tasks 2 and 3.

## File Structure

| File | Responsibility |
|---|---|
| `artifacts/sail-lamp/spec.json`, `tests/baseline_spec.json` | Gain the hull and deck keys below |
| `artifacts/sail-lamp/hull_geom.py` (new) | Pure geometry of the base: outlines, profile, cavity, lid, posts, plinth, supply check, expected volumes, `check()` |
| `artifacts/sail-lamp/tests/test_hull_geom.py` (new) | Tests for it |
| `artifacts/sail-lamp/make_sail_lamp.py` | `PARTS` gains `hull`, `deck` and `lamp`; `hull_tables`, `deck_tables`; `BUILDS` gains both; `main` runs `hull_geom.check` for them |
| `artifacts/sail-lamp/parts/hull_part.py`, `parts/deck_part.py` (new) | The build logic |
| `artifacts/sail-lamp/hull_author.py`, `deck_author.py` (generated, committed) | What is bundled and sent to Fusion |
| `artifacts/sail-lamp/lamp_geom.py` (new) | Where each part sits in the assembled lamp: one rigid move per part |
| `artifacts/sail-lamp/tools/export_smt.py` (new), `tools/session.py` | Write a part's solid bodies to a file; make a part's document the active one |
| `artifacts/sail-lamp/parts/lamp_part.py` (new), `lamp_author.py` (generated) | The whole lamp in one document |
| `artifacts/sail-lamp/README.md` | Sections for the hull, the deck and the whole lamp; status |

New spec keys (all millimetres unless marked): `hull_l` 290, `hull_h` 46, `hull_b` 40 (half beam), `hull_mid` 130, `hull_aft` 42, `hull_par` 212, `sheer_low` 100, `sheer_bow` 7, `sheer_stern` 3.5, `wl` 15, `side_lean` 5.6 (degrees), `bilge_c` 2.5, `hull_wall` 2.0, `lid_t` 4, `lid_fit` 0.3, `post_d` 9, `post_x` [28, 224], `post_y` 14, `deck_bore_d` 6.5, `deck_bore_h` 31, `deck_clear_d` 3.4, `deck_pilot_d` 2.6, `deck_pilot_l` 3.4, `mast_x` 145, `yaw` 12 (degrees), `plinth_l` 180, `plinth_aft` 100, `plinth_w` 21, `plinth_h` 6, `wire_hole` [8, 9.5], `wire_off` 1.25, `psu` [167, 55, 26], `psu_x` 42, `plate_t` 3.

---

### Task 1: Hull geometry module

**Confidence:** 88% (the offset of the deck outline near the bow's point is the least certain piece of arithmetic)

**Files:**
- Create: `artifacts/sail-lamp/hull_geom.py`, `artifacts/sail-lamp/tests/test_hull_geom.py`
- Modify: `artifacts/sail-lamp/spec.json`, `artifacts/sail-lamp/tests/baseline_spec.json`

**Interfaces:**
- Consumes: `sail_geom.load_spec(path=None, overrides=None)`; the boom's bolt offset `boom_bolt_off`, mast bolt offset `bolt_u`, `tenon_w`, `frame_d`, `slot_c`, `boom_h`, `chan_w`, `step_w` from the existing spec.
- Produces (all take `spec`, lengths in mm, points as `(x, y)` or `(x, z)`):
  - `sheer(spec, x) -> float`; `deck_half(spec, x) -> float` (the page's `d`, defined for 8 <= x <= 290)
  - `profile(spec) -> [(x, z)]`: the side view, closed, counter-clockwise: counter, flat bottom, stem, then the sheer line sampled every 2 mm back to the transom
  - `outline_at(spec, z, inset=0.0, n=120) -> [(x, y)]`: the port half of the hull's outer section at height z before the profile cuts it, from the stern end to the bow point on the centreline; `inset` moves it inward (the wall, the lid fit)
  - `lid_outline(spec) -> [(x, y)]`: `outline_at(z = hull_h - lid_t, inset = hull_wall + lid_fit)`, its ends cut `lid_fit` inside the transom and stem walls (the transom taken at its rim)
  - `sail_axis(spec) -> ((ux, uy), (vx, vy))`; `to_hull(spec, u, v) -> (x, y)`
  - `plinth_corners(spec) -> [(x, y)] * 4`; `lid_holes(spec) -> {"mast_bolt": (x, y), "wire": (x, y), "boom_bolts": [(x, y), (x, y)], "deck_pilots": [(x, y)] * 4}`; `posts(spec) -> [(x, y)] * 4`
  - `psu_clearance(spec) -> {"side": float, "top": float}`
  - `expect(spec) -> {"hull_outer_mm3", "lid_mm3", "plinth_mm3", "hull_bbox_mm", "deck_bbox_mm"}` (the outer volume by summing horizontal slices 0.25 mm thick; the others in closed form or by polygon area)
  - `check(spec) -> [str]`: empty when buildable

- [ ] **Step 1: Write the failing tests** in `tests/test_hull_geom.py`, reading `baseline_spec.json` through a `spec` fixture:

```python
def test_lines_are_the_design_pages(spec):
    assert h.deck_half(spec, 8) == pytest.approx(25.12, abs=0.01)      # transom half width
    assert h.deck_half(spec, 130) == pytest.approx(40.0)               # widest, 55 % aft of the bow
    assert h.deck_half(spec, 290) == pytest.approx(0.0, abs=1e-9)
    assert h.sheer(spec, 100) == pytest.approx(46.0)
    assert h.sheer(spec, 290) == pytest.approx(53.0)
    assert h.sheer(spec, 8) == pytest.approx(48.96, abs=0.01)

def test_profile_is_the_drawn_side_view(spec):
    p = h.profile(spec)
    for corner in ((0.0, 15.0), (15.0, 0.0), (240.08, 0.0), (246.01, 6.0), (254.98, 15.0), (290.0, 53.0)):
        assert any(abs(x - corner[0]) < 0.01 and abs(z - corner[1]) < 0.01 for x, z in p)
    assert min(x for x, _ in p) == 0.0 and max(x for x, _ in p) == 290.0

def test_ends_rise_at_45_degrees_or_steeper(spec):
    assert h.check(spec) == []
    assert any("45" in m for m in h.check(dict(spec, hull_par=180.0)))   # a longer, shallower bow

def test_sides_lean_in_towards_the_bottom(spec):
    top, low = h.outline_at(spec, 46.0), h.outline_at(spec, 0.0)
    assert max(y for _, y in top) == pytest.approx(40.0, abs=0.02)
    assert max(y for _, y in low) == pytest.approx(40.0 - 46 * math.tan(math.radians(5.6)), abs=0.05)

def test_lid_drops_into_the_cavity(spec):
    lid, cav42 = h.lid_outline(spec), h.outline_at(spec, 42.0, inset=2.0)
    assert max(y for _, y in cav42) - max(y for _, y in lid) == pytest.approx(0.3, abs=0.02)
    assert max(y for _, y in h.outline_at(spec, 46.0, inset=2.0)) > max(y for _, y in cav42)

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
    assert h.expect(spec)["hull_bbox_mm"] == pytest.approx((290.0, 80.1, 53.0), abs=0.1)
    assert any("bed" in m for m in h.check(dict(spec, hull_l=310.0)))
```

- [ ] **Step 2: Run them and watch them fail**

Run: `python -m pytest artifacts/sail-lamp/tests/test_hull_geom.py -q`
Expected: collection error, `No module named 'hull_geom'`.

- [ ] **Step 3: Add the spec keys** to `spec.json` and `tests/baseline_spec.json` with the values listed under File Structure.

- [ ] **Step 4: Implement `hull_geom.py`** with the signatures above. `sheer` and `deck_half` are the page's `sheer` and `d` with the spec's names. The lean moves the outline in by `(hull_h - z) * tan(side_lean)` below the deck and out above it; `inset` adds to that. Offset the sampled half outline along its normals, then cut it where it crosses the centreline. `check()` messages name what is wrong: an end shallower than 45 degrees, the supply's clearance, the plinth, a post or a hole less than 1.5 mm inside the lid, a post inside the supply bay or within 6 mm of a boom bolt, the hull longer than 300 mm ("bed").

- [ ] **Step 5: Run the tests**

Run: `python -m pytest artifacts/sail-lamp/tests -q`
Expected: all pass, the existing 73 included.

- [ ] **Step 6: Commit and push**

```bash
git add artifacts/sail-lamp/hull_geom.py artifacts/sail-lamp/tests/test_hull_geom.py artifacts/sail-lamp/spec.json artifacts/sail-lamp/tests/baseline_spec.json
git commit -m "Sail lamp base: hull geometry module"
git push
```

### Task 2: The hull

**Confidence:** 60% (a tapered extrude of a pointed spline outline, cut by a profile and then shelled, has not been built in this repo; the fallbacks are decided below)

**Files:**
- Create: `artifacts/sail-lamp/parts/hull_part.py`, `artifacts/sail-lamp/hull_author.py` (generated)
- Modify: `artifacts/sail-lamp/make_sail_lamp.py`, `artifacts/sail-lamp/tests/test_make.py`, `artifacts/sail-lamp/README.md`

**Interfaces:**
- Consumes: `hull_geom` as in Task 1; `common_part.py` (`add_params`, `expect_close`, `expect_bbox`, `expect_healthy`, `downward_faces`, `mm3`, `report`, `HEALTHY`); `BuildCtx.plane_at_z`.
- Produces: `hull_tables(spec) -> (params, tables, expect, opts)`; bodies `hull_under` (below `wl`) and `hull_topsides`; `out/hull.3mf` with those two parts; the measured cavity half-widths at 42 mm at X = 42, 145 and 209 in the report line as `cavity_42_mm`.

- [ ] **Step 1: Write the failing tests** in `tests/test_make.py`:

```python
def test_hull_tables_follow_the_spec():
    ns = {}
    exec(m.render("hull", g.load_spec(BASE), "hull").split("import adsk.core")[0], ns)
    names = [p[0] for p in ns["PARAMS"]]
    for want in ("hull_h", "side_lean", "bilge_c", "hull_wall", "wl", "post_d", "deck_bore_d", "deck_bore_h", "deck_clear_d"):
        assert want in names
    assert len(ns["BOTTOM"]) > 100                                  # the whole outline at z = 0, both sides
    assert (290.0, 53.0) in [tuple(p) for p in ns["PROFILE"]]
    assert len(ns["POSTS"]) == 4 and ns["EXPECT"]["bbox_mm"] == pytest.approx((290.0, 80.1, 53.0), abs=0.1)

def test_hull_and_deck_are_builds():
    assert {"hull", "deck"} <= set(dict(m.BUILDS))
```

Also add `hull_author.py` and `deck_author.py` to the list in `test_all_writes_every_script_and_layer_table`.

- [ ] **Step 2: Run them and watch them fail**

Run: `python -m pytest artifacts/sail-lamp/tests/test_make.py -q`
Expected: FAIL, `KeyError: 'hull'` from `TABLES`.

- [ ] **Step 3: Add `hull_tables` and the `hull` build to the generator.** Tables: `BOTTOM` (the whole closed outline at z = 0, both sides, from `outline_at`), `PROFILE`, `POSTS`. `opts`: `max_bodies` 6, `liveness_budget_s` 180. `main` calls `hull_geom.check` for `hull` and `deck`.

- [ ] **Step 4: Write `parts/hull_part.py`.** Stages, each followed by its check:
  1. `hull_bottom` sketch on the bed: the closed outline as one fitted spline plus the transom line, fixed. Extrude it up `hull_h + sheer_bow + 1 mm` with a taper of `side_lean` outward.
  2. `hull_profile` sketch on the XZ plane: the closed profile, fixed. Intersect: extrude it symmetrically `hull_b * 3` with the intersect operation. Check the bounding box and `hull_outer_mm3` within 1%.
  3. Chamfer the bottom face's outer edges `bilge_c` at 45 degrees (edges picked by predicate: both ends at z = 0).
  4. Shell `hull_wall`, removing the sheer face (the one face whose every sample point has an upward normal and lies above `hull_h - 1 mm`).
  5. Posts: four circles `post_d` at `POSTS`, extruded from the floor to `hull_h - lid_t`, joined. Bores: `deck_bore_d` from the bed up `deck_bore_h`, a 45 degree cone to `deck_clear_d`, then `deck_clear_d` through the post's top.
  6. Whole-part checks: one body; no downward face steeper than 45 degrees above 0.1 mm (`downward_faces`); the bed face at z = 0; cavity half-widths at 42 mm measured and compared with `outline_at(spec, 42, inset=hull_wall)` within 0.15 mm.
  7. Cut at `wl` with a plane into `hull_under` and `hull_topsides`; volumes add up to the one body within 0.01%.

  Fallbacks, in order, if stage 1 or 4 fails: a loft between the outline at z = 0 and the outline at the top (two fixed sketches, same point count) in place of the taper; then a shell of 2.0 mm built as an inner tapered cut in place of the shell feature. Record which was used as a ruling.

- [ ] **Step 5: Generate, bundle, gate, build** (one command at a time; check each exit code)

```
python artifacts/sail-lamp/make_sail_lamp.py hull
python -m fusionhelper.bundle artifacts/sail-lamp/hull_author.py
python -m fusionhelper.preflight artifacts/sail-lamp/hull_author.bundled.py
python artifacts/sail-lamp/tools/session.py newdoc
python artifacts/sail-lamp/tools/session.py run artifacts/sail-lamp/hull_author.bundled.py
```

Expected: preflight exit 0; `FH_VERDICT1` status `pass` or `pass_partial` with constraints, timeline, interference and liveness passing; `FH_RESULT` with `bbox_mm` about `[290, 80.1, 53]` and two bodies.

- [ ] **Step 6: Render and export**

```
python artifacts/sail-lamp/tools/session.py shot artifacts/sail-lamp/out/hull_iso.png iso
python artifacts/sail-lamp/tools/session.py shot artifacts/sail-lamp/out/hull_top.png top
python artifacts/sail-lamp/tools/session.py shot artifacts/sail-lamp/out/hull_side.png front
python artifacts/sail-lamp/tools/export_3mf.py artifacts/sail-lamp/out/hull.3mf
```

Expected: `export: PASS`, two mesh objects. Ask the owner to save the document as `sail_hull`.

- [ ] **Step 7: Run the tests, record telemetry, commit and push**

Run: `python -m pytest artifacts/sail-lamp/tests -q` — expected: all pass.
Commit `make_sail_lamp.py`, `parts/hull_part.py`, `hull_author.py`, the tests, `out/hull*`, with the message "Sail lamp base: the hull".

### Task 3: The deck lid and plinth

**Confidence:** 80% (rectangles and holes on a turned axis are new here; everything else repeats the boom)

**Files:**
- Create: `artifacts/sail-lamp/parts/deck_part.py`, `artifacts/sail-lamp/deck_author.py` (generated)
- Modify: `artifacts/sail-lamp/make_sail_lamp.py`, `artifacts/sail-lamp/tests/test_make.py`, `artifacts/sail-lamp/README.md`

**Interfaces:**
- Consumes: `hull_geom.lid_outline`, `plinth_corners`, `lid_holes`, `sail_axis`, `expect`; Task 2's `cavity_42_mm` (to compare with the lid's measured half-widths).
- Produces: `deck_tables(spec)`; one body `deck` (lid and plinth joined); `out/deck.3mf`; report line with `lid_half_mm` at X = 42, 145 and 209 and the measured hole centres.

- [ ] **Step 1: Write the failing test** in `tests/test_make.py`:

```python
def test_deck_tables_follow_the_spec():
    ns = {}
    exec(m.render("deck", g.load_spec(BASE), "deck").split("import adsk.core")[0], ns)
    p = dict((x[0], x[1]) for x in ns["PARAMS"])
    assert (p["lid_t"], p["plinth_h"], p["yaw"]) == ("4 mm", "6 mm", "12 deg")
    assert len(ns["LID"]) > 100 and len(ns["PLINTH"]) == 4
    assert set(ns["HOLES"]) == {"mast_bolt", "wire", "boom_bolts", "deck_pilots"}
    assert ns["EXPECT"]["bbox_mm"][2] == pytest.approx(10.0)
```

- [ ] **Step 2: Run it and watch it fail**

Run: `python -m pytest artifacts/sail-lamp/tests/test_make.py -q`
Expected: FAIL, `KeyError: 'deck'`.

- [ ] **Step 3: Add `deck_tables` and the `deck` build to the generator.**

- [ ] **Step 4: Write `parts/deck_part.py`.** The lid outline is a fixed sketch on the bed, extruded `lid_t`. A construction plane and axis for the sail are set by angle `yaw` about a vertical axis through the mast, so the plinth, slot and holes are dimensioned along u and v and follow `yaw`, `plinth_l`, `plinth_aft`, `plinth_w`, `tenon_w`, `frame_d`, `slot_c`, `bolt_u`, `boom_bolt_off`, `wire_off`. Derive the sketch's axes from `sketchToModelSpace` (R6). Plinth joined on top; slot through the plinth only; the mast bolt hole, the wire hole and the boom bolt holes through the lid (boom bolts through the plinth too); four pilot holes `deck_pilot_d` x `deck_pilot_l` up from the underside. Checks: volume stages against `expect`; every hole's measured centre within 0.05 mm of `lid_holes`; the lid's half-widths within 0.15 mm of `lid_outline`; one body; nothing overhangs.

- [ ] **Step 5: Generate, bundle, gate, build** as in Task 2 with `deck`.

Expected: preflight exit 0; verdict `pass` or `pass_partial`; `FH_RESULT` with `bbox_mm` z of 10.

- [ ] **Step 6: Render and export**

```
python artifacts/sail-lamp/tools/session.py shot artifacts/sail-lamp/out/deck_iso.png iso
python artifacts/sail-lamp/tools/session.py shot artifacts/sail-lamp/out/deck_top.png top
python artifacts/sail-lamp/tools/session.py shot artifacts/sail-lamp/out/deck_below.png below
python artifacts/sail-lamp/tools/export_3mf.py artifacts/sail-lamp/out/deck.3mf
```

Expected: `export: PASS`. Ask the owner to save the document as `sail_deck`.

- [ ] **Step 7: Run the tests, record telemetry, commit and push** with the message "Sail lamp base: the deck lid and plinth".

### Task 4: Hull fittings: the plug hole, the dial and the controller board

**Confidence:** 70% (holes cut square to a leaning face and pillars that cross the waterline cut are new; the deck is rebuilt because two posts move)

The owner asked for these on 2026-12-30: "there's no plug hole in the boat and I want to be able to bolt the teensy in place", then "we need to put a dial on it the dial will be a standard potentiometer". The sizes below are the builder's defaults for parts not yet in hand; each is one number in `spec.json`.

| Fitting | Default | Why |
|---|---|---|
| Plug hole | For a PG7 cable gland: 12.5 mm, on the starboard side of the transom, centre 8.5 mm off the centreline and 28 mm up | The design's fixed mains lead through a strain-relief gland. A PG7 nut (19 mm across flats) is the largest that fits beside the dial on a transom 40 mm wide inside; an M16 gland's nut (22 mm) does not |
| Dial | For a 16 mm potentiometer with an M7 bush: 7.2 mm, on the port side, centre 10.75 mm off the centreline and 28 mm up; body taken as 17 mm across | The design's pattern knob. No hole for the pot's anti-turn tab: snip the tab, or add one number later |
| Hole shape | Both are teardrops: round below, closing to a point above at 45 degrees | A round hole's roof overhangs. The gland's flange and the dial's washer cover the point |
| Controller board | Stripboard 44 x 28 mm on four pillars 7 mm across, holes 3 mm in from each corner, M3 bolts tapping 2.6 mm pilots 8 mm deep. Board's underside 31 mm up, its aft edge 212 mm from the stern, centred | The Teensy 4.0 has no mounting holes, so the board that carries it is what bolts down. This is the largest rectangle the bow takes with the Teensy lying fore and aft; at 31 mm up it clears the supply's output terminals below and leaves 11 mm to the lid |
| Bow deck posts | Moved from 224 mm, 14 mm either side, to 216 mm, 21 mm either side | They stood where the board goes. Their bolts still come up through the flat of the bottom. The starboard pilot lands under the plinth; the port one is under the bare lid, as at the stern |

**Files:**
- Modify: `artifacts/sail-lamp/spec.json`, `tests/baseline_spec.json`, `hull_geom.py`, `tests/test_hull_geom.py`, `make_sail_lamp.py`, `tests/test_make.py`, `parts/hull_part.py`, `hull_author.py` and `deck_author.py` (generated), `out/hull*`, `out/deck*`

**Interfaces:**
- Consumes: Tasks 1 to 3 as built. `spec["post_y"]` becomes a list, stern then bow.
- Produces:
  - spec keys: `cord_hole_d` 12.5, `cord_nut_af` 19, `cord_y` -8.5, `dial_hole_d` 7.2, `dial_body_d` 17, `dial_y` 10.75, `fit_z` 28, `ctrl_board` [44, 28], `ctrl_x` 212, `ctrl_z` 31, `ctrl_hole_in` 3, `ctrl_boss_d` 7, `ctrl_pilot_d` 2.6, `ctrl_pilot_l` 8; `post_x` [28, 216], `post_y` [14, 21]
  - `hull_geom.transom_holes(spec) -> {"cord": (y, z, d), "dial": (y, z, d)}`: centres on the transom's outer face, z measured up from the bed
  - `hull_geom.ctrl_bosses(spec) -> [(x, y)] * 4`
  - `hull_geom.check` gains: the gland's nut (a hexagon, flats upright) and the dial's body each 0.5 mm or more inside the side wall at every height they span, 1 mm or more from each other, below the lid and above the counter ("gland", "dial"); every corner of the board 0.8 mm or more inside the cavity at `ctrl_z`, the board's underside 5 mm or more above the stem's inner slope, the board 1 mm or more clear of every post ("board")
  - hull report line gains `transom_holes_mm` (each hole's measured centre and width) and `ctrl_boss_top_mm`
  - bodies and their names unchanged: `hull_under`, `hull_topsides`, `deck`

- [ ] **Step 1: Write the failing tests** in `tests/test_hull_geom.py`:

```python
def test_plug_hole_and_dial_sit_either_side_of_the_transom(spec):
    t = h.transom_holes(spec)
    assert t["cord"] == pytest.approx((-8.5, 28.0, 12.5)) and t["dial"] == pytest.approx((10.75, 28.0, 7.2))
    assert h.check(spec) == []
    assert any("gland" in m for m in h.check(dict(spec, cord_hole_d=16.0, cord_nut_af=22.0)))   # an M16 nut meets the side wall
    assert any("dial" in m for m in h.check(dict(spec, dial_y=3.0)))                             # the pot's body meets the gland's nut

def test_controller_board_pillars_fit_the_bow(spec):
    assert h.ctrl_bosses(spec) == pytest.approx([(215.0, 11.0), (215.0, -11.0), (253.0, 11.0), (253.0, -11.0)])
    assert any("board" in m for m in h.check(dict(spec, ctrl_board=[50, 28])))    # too long: the bow closes in
    assert any("board" in m for m in h.check(dict(spec, post_x=[28, 224], post_y=[14, 14])))   # the old posts stand in it

def test_bow_posts_moved_clear_of_the_board(spec):
    assert h.posts(spec) == pytest.approx([(28.0, 14.0), (28.0, -14.0), (216.0, 21.0), (216.0, -21.0)])
    assert h.lid_holes(spec)["deck_pilots"] == pytest.approx(h.posts(spec))
```

and in `tests/test_make.py`: the hull's tables carry `HOLES` (the two transom holes) and `BOSSES` (four), and its parameters include `cord_hole_d`, `dial_hole_d`, `fit_z`, `ctrl_z`, `ctrl_boss_d`, `ctrl_pilot_d`.

- [ ] **Step 2: Run them and watch them fail** (`AttributeError: module 'hull_geom' has no attribute 'transom_holes'`; `KeyError: 'HOLES'`).

- [ ] **Step 3: Add the spec keys, the geometry and the checks; run the geometry tests: all pass.**

- [ ] **Step 4: Extend `parts/hull_part.py`**, before the waterline cut:
  - Pillars: four circles `ctrl_boss_d` at `BOSSES`, each extruded from the hull's inner surface below it (the floor aft, the stem's slope forward) up to `ctrl_z`, joined; then a pilot `ctrl_pilot_d`, `ctrl_pilot_l` deep, down from each top. Check: four tops at `ctrl_z`, volume added and removed against the tables.
  - Transom holes: a sketch on the transom's outer face (the planar face found by predicate; axes from `sketchToModelSpace`), each hole a circle joined to a 45 degree point towards the sheer, cut through the wall only. Check: each hole's centre and width measured on the model; the wall is open at each centre and solid 2 mm outside each rim.
  - The whole-part checks of Task 2 stay as they are, the overhang check included: no exemption for the holes.
  - At the waterline cut the pillars' upper parts are joined back to `hull_under`, as the posts are.

- [ ] **Step 5: Generate, bundle, gate and build the hull** in a new document, as in Task 2. Expected: verdict `pass` or `pass_partial`; two bodies; `downward_faces` 0; `transom_holes_mm` within 0.1 mm of the tables.

- [ ] **Step 6: Regenerate, bundle, gate and build the deck** in a new document, as in Task 3 (its pilots follow the posts). Expected: the two forward pilots measured at (216, 21) and (216, -21).

- [ ] **Step 7: Render and export both** (`out/hull_iso.png`, `hull_top.png`, `hull_side.png`, `out/hull_stern.png` with the `back` view, `out/hull.3mf`; the deck's files as in Task 3). The earlier hull and deck documents are superseded; list them for the owner. Ask the owner to save the new ones as `sail_hull` and `sail_deck`.

- [ ] **Step 8: Run the tests, record telemetry, commit and push** with the message "Sail lamp base: plug hole, dial hole and controller board pillars".

### Task 5: The whole lamp in one Fusion document

**Confidence:** 65% (bringing solid bodies from five documents into one, placed, has not been done in this repo; the route and its fallback are decided below)

The owner asked for this on 2026-12-30: "I want to build the entire ship in a single fusion document". It replaces the pictures drawn from meshes that this task first planned.

**Files:**
- Create: `artifacts/sail-lamp/lamp_geom.py`, `artifacts/sail-lamp/tests/test_lamp_geom.py`, `artifacts/sail-lamp/tools/export_smt.py`, `artifacts/sail-lamp/parts/lamp_part.py`, `artifacts/sail-lamp/lamp_author.py` (generated)
- Modify: `artifacts/sail-lamp/make_sail_lamp.py`, `artifacts/sail-lamp/tests/test_make.py`, `artifacts/sail-lamp/tools/session.py`, `artifacts/sail-lamp/README.md`, `docs/superpowers/specs/2026-12-25-sail-lamp-design.md`

**Interfaces:**
- Consumes: `hull_geom.to_hull`, `sail_axis`; `sail_geom.band_table`; the five built parts (`hull`, `deck`, `boom`, `frame`, `hat`), each in its own Fusion document in print orientation; the report lines of the latest hull and deck builds (Task 4).
- Produces:
  - `lamp_geom.place(part, spec) -> ((r00, r01, r02, tx), (r10, r11, r12, ty), (r20, r21, r22, tz))`: the rigid move, in mm, that takes a part from its print coordinates to hull coordinates; `lamp_geom.PARTS = ("hull", "deck", "boom", "frame", "hat")`; `lamp_geom.bbox(spec) -> (x, y, z)` of the assembled lamp
  - `out/<part>.smt`: each part's solid bodies, written by `tools/export_smt.py`
  - `lamp_author.py`: builds the document `sail_lamp`, every body placed, named and coloured
  - `out/lamp_iso.png`, `out/lamp_side.png`, `out/lamp_top.png`, `out/lamp_bow.png`

Where each part goes (hull coordinates; u and v as in "Coordinates"):

| Part | Print coordinates | Placed |
|---|---|---|
| hull | as built | unmoved |
| deck | underside on the bed | lifted `hull_h - lid_t` |
| boom | long axis X, underside on the bed, centred on the mast slot | turned so +X is +u, centre at the mast, underside at `hull_h + plinth_h` |
| frame | lying flat: +X is +u, +Y runs from the tenon's foot up the mast (mast top at Y = 0), +Z is the open side | stood up: +Y to +Z, +X to +u, +Z to -v; mast axis at the mast, tenon's foot at `hull_h` |
| hat | standing: X along the sail, Y through it, skirt's edge on the bed | turned so +X is +u, centre at the mast, lifted `hull_h + plinth_h + boom_h - skirt` |

- [ ] **Step 1: Write the failing tests** in `tests/test_lamp_geom.py`:

```python
def move(m, p):
    return tuple(sum(m[i][j] * p[j] for j in range(3)) + m[i][3] for i in range(3))

def test_hull_stays_and_the_deck_is_lifted(spec):
    assert move(lg.place("hull", spec), (10.0, 5.0, 3.0)) == pytest.approx((10.0, 5.0, 3.0))
    assert move(lg.place("deck", spec), (145.0, 0.0, 0.0)) == pytest.approx((145.0, 0.0, 42.0))

def test_hat_stands_in_the_groove_turned_with_the_sail(spec):
    a = math.radians(12)
    assert move(lg.place("hat", spec), (0.0, 0.0, 0.0)) == pytest.approx((145.0, 0.0, 55.0))
    assert move(lg.place("hat", spec), (100.0, 0.0, 301.0)) == pytest.approx(
        (145 + 100 * math.cos(a), -100 * math.sin(a), 356.0))

def test_frame_stands_on_the_deck_with_its_open_side_to_starboard(spec):
    a = math.radians(12)
    assert move(lg.place("frame", spec), (0.0, -307.0, 6.0)) == pytest.approx((145.0, 0.0, 46.0))   # tenon's foot, mid-depth
    assert move(lg.place("frame", spec), (0.0, 0.0, 6.0))[2] == pytest.approx(353.0)                # mast top, 3 below the hat's
    open_side = move(lg.place("frame", spec), (0.0, -100.0, 12.0))
    assert (open_side[0], open_side[1]) == pytest.approx((145 - 6 * math.sin(a), -6 * math.cos(a)))
    bolt = move(lg.place("frame", spec), (10.0, -307.0, 6.0))
    assert (bolt[0], bolt[1]) == pytest.approx(h.lid_holes(spec)["mast_bolt"])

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
    assert lg.bbox(spec)[2] == pytest.approx(356.0, abs=0.05)
```

- [ ] **Step 2: Run them and watch them fail**

Run: `python -m pytest artifacts/sail-lamp/tests/test_lamp_geom.py -q`
Expected: collection error, `No module named 'lamp_geom'`.

- [ ] **Step 3: Implement `lamp_geom.py`**, then run the tests: all pass.

- [ ] **Step 4: Write `tools/export_smt.py` and a `session.py activate <part>` command.** `activate` makes active the open document whose root bodies are that part's (matched by body names: `hull_under`, `deck`, `boom`, `frame`, `band_01`) and fails, naming the part, when none or more than one is open. `export_smt.py <out.smt>` writes the active document's root bodies as one SMT file and prints their count and total volume. If a part's document is not open, rebuild it first in a new document from its committed script (bundle, preflight, run, as in Task 2). Never close or save a document.

- [ ] **Step 5: Write `parts/lamp_part.py` and add the `lamp` build to the generator.** The script reads the five SMT files with `TemporaryBRepManager.createFromFile`, moves each body with `TemporaryBRepManager.transform` by `place(part, spec)` (the tables carry the twelve numbers per part; Fusion works in cm), and adds them to the root inside one base feature. Names: `hull_under`, `hull_topsides`, `deck`, `boom`, `frame`, and the hat's pieces `band_NN` / `sail_NN` from the bed up, told apart by height against `BANDS`. Colours: white for the hull and deck, black for the boom, the frame and the bands, clear for the sail. The folder that holds the SMT files is given at run time and never written into a committed file. Checks in the script: each part's volume within 0.05% of the volume its own build reported (in the tables as `EXPECT`); the whole lamp's bounding box against `lamp_geom.bbox` within 0.2 mm. `FH_OPTS`: `max_bodies` 40, so the verification stub's interference check runs over every body.

  The interference check is this task's finding, not a formality. Bodies that touch are expected (lid on posts, boom on plinth, tenon on lid, band on sail). Any overlap the stub reports is recorded with its pair, volume and place, and reported: do not add it to `INTERFERENCE_ALLOWED` and do not move a part to make it pass.

  Fallback if `createFromFile` cannot read what `export_smt.py` writes: export STEP and bring each file in with `importManager.importToTarget`, then move the imported bodies. Record which was used.

- [ ] **Step 6: Export, generate, bundle, gate, build** (one command at a time; check each exit code)

```
python artifacts/sail-lamp/tools/session.py activate hull
python artifacts/sail-lamp/tools/export_smt.py artifacts/sail-lamp/out/hull.smt
   ... the same pair for deck, boom, frame and hat
python artifacts/sail-lamp/make_sail_lamp.py lamp
python -m fusionhelper.bundle artifacts/sail-lamp/lamp_author.py
python -m fusionhelper.preflight artifacts/sail-lamp/lamp_author.bundled.py
python artifacts/sail-lamp/tools/session.py newdoc
python artifacts/sail-lamp/tools/session.py run artifacts/sail-lamp/lamp_author.bundled.py
```

Expected: preflight exit 0; `FH_RESULT` with 26 bodies and `bbox_mm` z of 356; `FH_VERDICT1` with timeline passing and the interference check run. A verdict of `fail` on interference alone is a result to report with the clashing pairs, not a reason to retry.

- [ ] **Step 7: Render**

```
python artifacts/sail-lamp/tools/session.py shot artifacts/sail-lamp/out/lamp_iso.png iso
python artifacts/sail-lamp/tools/session.py shot artifacts/sail-lamp/out/lamp_side.png front
python artifacts/sail-lamp/tools/session.py shot artifacts/sail-lamp/out/lamp_top.png top
python artifacts/sail-lamp/tools/session.py shot artifacts/sail-lamp/out/lamp_bow.png back
```

Ask the owner to save the document as `sail_lamp`.

- [ ] **Step 8: Update the README** (the hull, the deck, the whole lamp and how to rebuild it, print sheet rows for the two new parts, the lid-to-cavity gap from Tasks 2 and 3, any interference found, status) **and the spec** (section 5.2 part 4: the builder's calls above, dated; section 7: what stage B still has to decide).
- [ ] **Step 9: Run the tests, record telemetry, commit and push** with the message "Sail lamp: the whole lamp in one Fusion document".

---

## Left for stage B

- The transom's two holes and the controller board's pillars are in Task 4 at default sizes; correct them from the parts in hand.
- The supply's plate: the shell carries the bottom chamfer inside, so the floor's half-width at its ends (42 and 209 mm) is about 26.7 mm. A 3 mm plate must be about 53 mm wide there, or bevelled; a plate the supply's full 55 mm fouls by about 0.8 mm a side (calculated in Task 2, not measured).
- The fuse holder and the earth bond to the supply's case.
- Vents, their number and place, after T3's temperatures.
- The aluminium plate: whether it lies on the printed floor or replaces part of it, its shape between the leaning walls, and how it and the supply are held.
- The connector in the mast wires.
- Whether the deck bolts tap the lid or go into heat-set inserts.

## Assumptions

| # | Assumption | Status | If wrong |
|---|---|---|---|
| 1 | The owner wants the hull and deck drawn now, before T3, accepting a redraw of the hull if T3 fails | Inferred from "you haven't generated the boat deck or body" (2026-12-30); not confirmed | Wait for T3; nothing here is lost but the hull's outline |
| 2 | Slab sides with one lean and a chamfered bottom edge read as "curved and sleek" in the hand, the curve being in the plan view and the sheer | Designer's judgement; the page drew a four-point section | Add a second, steeper lean below 6 mm, or soften the chamfer's upper edge |
| 3 | A 2.0 mm wall is stiff enough for a 290 mm hull in PETG HF | Untested | 2.4 mm, which leaves the supply 0.5 mm each side |
| 4 | Four posts hold a 4 mm lid flat and steady under the sail | Untested (spec assumption 28) | Two more rests amidships beside the supply, or ribs under the lid |
| 5 | An M3 bolt tapping 3 mm of PETG holds the lid | Untested | Heat-set inserts: one diameter in `spec.json` |
| 6 | The frame's +u end, with the mast bolt, is the sail's forward end | Builder's call; the sail assembly plan says "10 mm forward of the mast centreline" | Mirror `bolt_u` and `wire_off` in the deck |
| 7 | The supply's size is the datasheet's 167 x 55 x 26 mm with nothing standing proud at its lower corners | From the spec; the part is not in hand | Widen the bay by thinning the wall locally, in stage B |
