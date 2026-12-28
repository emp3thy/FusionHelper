# Sail lamp

A desk lamp shaped like a tiered ship's sail, after Portsmouth's Sails of the
South. An LED strip lies along the foot of every tier and shines up inside a
one-piece translucent sail (the "hat") that lowers over a wired frame and
stands in a groove round a boom. Design:
`docs/superpowers/specs/2026-12-25-sail-lamp-design.md`. Design page:
`design/index.html`.

This folder holds the sail assembly: frame, hat and boom, and the pieces for
test T1. The base (deck and hull) and the firmware are separate work.

## How the pieces fit

```
spec.json -> sail_geom.py -> make_sail_lamp.py -> <name>_author.py -> bundle -> gate -> Fusion
(the one     (tables and     (+ parts/common_part.py,   (generated)
 design)      checks)          parts/<part>_part.py)
```

| File | What |
|---|---|
| `spec.json` | Every number of the sail assembly. Change the design here |
| `sail_geom.py` | Pure geometry: the outline, the rows of arms, pixel counts, clearances, the colour-change table, closed-form volumes, and `check()`, which says why a spec cannot be built |
| `make_sail_lamp.py` | Writes `<name>_author.py` for one part. Refuses a spec that `check()` faults |
| `parts/` | Hand-written build logic. Edit these, never a generated `*_author.py` |
| `tools/session.py` | Probe Fusion, open a new document, run a bundle, take a render, list the open documents, close a superseded build |
| `tools/export_3mf.py` | Export the active document as one 3MF and check its volume |
| `tests/` | Offline tests: `python -m pytest artifacts/sail-lamp/tests -q` |
| `out/` | Renders, logs, 3MF files |

## Build a part

Each part is built in a new, empty Fusion document, in the orientation it
prints in, with the bed at z = 0. Run the commands one at a time and check
each exit code.

```
python artifacts/sail-lamp/make_sail_lamp.py frame
python -m fusionhelper.bundle artifacts/sail-lamp/frame_author.py
python -m fusionhelper.preflight artifacts/sail-lamp/frame_author.bundled.py     # must exit 0
python artifacts/sail-lamp/tools/session.py newdoc
python artifacts/sail-lamp/tools/session.py run artifacts/sail-lamp/frame_author.bundled.py
python artifacts/sail-lamp/tools/session.py shot artifacts/sail-lamp/out/frame.png top
python artifacts/sail-lamp/tools/export_3mf.py artifacts/sail-lamp/out/frame.3mf
```

The script stops with a named error if a measured number disagrees with
`sail_geom.py`: volumes after each stage, the bounding box, where the pilot
hole landed, any face that overhangs past 45 degrees. Test pieces add `--t1`;
single values are overridden with `--set key=value`.

## The frame

![Frame, as it lies on the bed](out/frame_iso.png)

Mast, 20 arms, two foot rails and the tenon in one piece, 231 x 310 x 12 mm,
121 cm3. White PETG, lying on its back: closed side on the bed, open side up,
no supports. The wire channel and the strip steps are cut 9.5 mm deep from
the open side. A step stops at the mast's side, so the mast keeps both its
3 mm walls from tip to tenon; the strip's wires reach the channel through a
notch 4 mm deep in the wall (`notch_w`), which leaves 8 mm of wall under it.

![The foot of the frame: tenon, pilot hole, channel and wire notches](out/frame_foot.png)

The arms stop 3.5 mm
inside the sail's outline. The tenon is 30 mm wide and has a 2.6 mm pilot hole
for the M3 mast bolt, 10 mm forward of the mast centreline.

In the Fusion document the origin is the centre of the mast's top end and the
frame hangs below it along -Y. Arm lengths (`len_01` to `len_11`) come from
the outline: regenerate, do not edit them.

`t1_frame` is the test stub: the bottom three crossbars, 231 x 69.5 x 12 mm,
an 8 mm tenon and no bolt hole. Side A (-X) has the 2.5 mm step in a 6 mm arm,
side B (+X) the 4 mm step in a 7.5 mm arm.

## The hat

![Hat, standing as it prints](out/hat_iso.png)

The sail: one shell, 238 x 16 x 301 mm, 0.8 mm skin, 93 cm3 (about 118 g of
PETG), open at the bottom. It prints standing on its bottom edge with no
supports. The outline is fixed art from `sail_geom.outline_pts`, drawn as one
spline; the edge of each face is rounded 4 mm and the solid is hollowed from
the bottom face. Nothing leans past 45 degrees below 286 mm; above that is the
rounded top of the headboard, 15 mm of it, which the owner accepted.

The hat is one body, so the dark bands are set in the slicer by layer height.
`out/hat_layers.json` lists where to change filament (the print starts dark;
0.2 mm layers). The generator refuses a spec whose changes do not land on
whole layers.

`t1_hat_06`, `t1_hat_08` and `t1_hat_10` are the test slices: the bottom
67 mm of the hat at 0.6, 0.8 and 1.0 mm skin (25, 34 and 42 g).
`out/t1_hat_08_band8_layers.json` is the same 0.8 mm slice with 8 mm bands
instead of 6: same model, different colour changes.

## Status (2026-12-28)

- Frame and T1 frame stub: every closed-form check within 0.001 %, verdict
  `pass_partial` (constraints, timeline and liveness pass; interference and
  clearance have nothing to check in a one-body part). Rebuilt once, after
  the owner asked whether the mast could stand on a 2.5 mm edge: it could
  not, and the strip steps now stop at the mast's side.
- Hat and three T1 slices: built on the first execute; solid within 0.004 %
  and shell within 0.03 % of the closed-form figures; same verdict. The
  slices were built twice (the first slice cut was dimensioned with bare
  numbers, which the verdict warned about).
- Logs, renders and 3MF files in `out/`.
- Nothing has been printed.
