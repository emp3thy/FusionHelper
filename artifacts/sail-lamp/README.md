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

Mast, 20 arms, two foot rails and the tenon in one piece, 230 x 307 x 12 mm,
120 cm3. Black PETG HF, lying on its back: closed side on the bed, open side up,
no supports. The wire channel and the strip steps are cut 9.5 mm deep from
the open side. A step stops at the mast's side, so the mast keeps both its
3 mm walls from tip to tenon; the strip's four wires (5 V, ground, data in,
data back) reach the channel through a notch in the wall, 4 mm deep
(`notch_w`) and as tall as the arm, which leaves 8 mm of wall under it.

![The foot of the frame: tenon, pilot hole, channel and wire notches](out/frame_foot.png)

The mast stops 3 mm below the hat's outer top (`top_gap`) and the arms stop
4 mm (`tip_gap`)
inside the sail's outline. The tenon is 30 mm wide and has a 2.6 mm pilot hole
for the M3 mast bolt, 10 mm forward of the mast centreline.

In the Fusion document the origin is the centre of the mast's top end and the
frame hangs below it along -Y. Arm lengths (`len_01` to `len_11`) come from
the outline: regenerate, do not edit them.

`t1_frame` is the test stub: the bottom three crossbars, 230 x 69.5 x 12 mm,
an 8 mm tenon and no bolt hole. Side A (-X) has the 2.5 mm step in a 6 mm arm,
side B (+X) the 4 mm step in a 7.5 mm arm.

## The hat

![Hat, standing as it prints](out/hat_iso.png)

The sail: one shell, 238 x 16 x 301 mm, 0.8 mm skin, 93 cm3 (about 118 g of
PETG), open at the bottom. It prints standing on its bottom edge with no
supports. The outline is fixed art from `sail_geom.outline_pts`, drawn as one
spline; the edge of each face is rounded 4 mm and the solid is hollowed from
the bottom face. Nothing leans past 45 degrees below 286 mm; above that is the
rounded top of the headboard, 15 mm of it, which closes as short bridges and
is not tested before the full print (spec assumption 25).

The bands are part of the model. The shell is built as one body and checked,
then cut at every colour change, so the hat is 21 bodies from the bed up:
`band_01`, `sail_01`, `band_02` and so on, 11 black and 10 clear, coloured in
Fusion. `tools/export_3mf.py` writes them as two parts, `hat_clear`
(68 cm3) and `hat_black` (25 cm3), each already in its place. In the slicer,
load the file as one object with two parts and give each part its filament.
Loading it that way has not been tried in Bambu Studio yet.

`out/hat_layers.json` lists the same colour changes by height (0.2 mm
layers), as a check and as a fallback: a one-colour model with a filament
change at each listed height gives the same print. The generator refuses a
spec whose changes do not land on whole layers.

`t1_hat_06`, `t1_hat_08` and `t1_hat_10` are the test slices: the bottom
67 mm of the hat at 0.6, 0.8 and 1.0 mm skin (25, 34 and 42 g).
`t1_hat_08_band8` is the 0.8 mm slice again with 8 mm bands instead of 6.
Each slice is cut into its bands the same way and exported as two parts.

## The boom

![Boom, as it prints](out/boom_iso.png)

The dark bar the sail stands on: 243 x 21 x 8 mm, 34 cm3 (about 43 g),
printed underside down, no supports. The hat's skirt drops 5 mm into a groove
1.4 mm wide that follows the hat's rounded corners; the frame's tenon passes
through the slot in the middle (30.4 x 12.4 mm); two 2.6 mm pilot holes, 6 mm
deep, 60 mm either side of the mast, take the M3 bolts that come up through
the deck. The wall between the slot and the groove is 0.7 mm for the slot's
30 mm: the thinnest thing in the assembly.

![The middle of the boom: groove and tenon slot](out/boom_middle.png)

The groove is placed from the boom's own size (`end_lip`, `side_lip`), so a
longer boom carries its groove with it. `bolt_off` moves the two holes apart
symmetrically, which no whole-body measure can see, so Fusion's liveness
sweep is told to skip it and the script steps it and reads the holes back
instead (`FH bolt_off live` in the log).

## T1 print sheet

Six prints. Beyond them the test needs only the strip offcuts, a controller
and a 5 V supply; the stub has no bolt hole and the boom lies loose on the
desk.

| Print | File | Filament | Orientation |
|---|---|---|---|
| Frame stub | `out/t1_frame.3mf` | Black PETG HF | Closed side down |
| Slice, 0.6 mm skin | `out/t1_hat_06.3mf` | Part `_clear` in translucent clear PETG, part `_black` in black PETG HF | Standing on its skirt |
| Slice, 0.8 mm skin | `out/t1_hat_08.3mf` | As above | Standing |
| Slice, 0.8 mm skin, 8 mm band | `out/t1_hat_08_band8.3mf` | As above | Standing |
| Slice, 1.0 mm skin | `out/t1_hat_10.3mf` | As above | Standing |
| Boom | `out/boom.3mf` | Black PETG HF | Underside down |

Materials are the owner's (2026-12-28): black PETG HF for the frame, the
boom and the hat's bands, translucent clear PETG for the hat, white PETG HF
for the hull and deck. "Dark" below means the black. The design was first
drawn for a white frame and a translucent white hat, so two things are new
to this test: black arms absorb light that white arms would have bounced
back, and a clear skin lets the frame, strips and wires show through. The
H2C prints the black and the clear from separate nozzles, so the colour
changes need no purge.

Each slice file holds two parts that are already in place: answer yes when
the slicer asks whether to load it as one object with several parts, then
set the `_black` part to the black filament and the `_clear` part to the
clear. The matching `out/*_layers.json` lists the same colour changes as
heights above the bed, for the layer height it was made for (0.2 mm); the
bands must start and end on whole layers. For another layer height, make the tables again with
`make_sail_lamp.py all --layer-h 0.1`: the generator stops, naming the
height, if a change does not fall on a whole layer (with this design the
changes are whole only at 0.1 and 0.2 mm).

The boom's groove is cut for the 0.8 mm skin. Judge how the slice slides on
and stands only with the 0.8 mm slice: the 1.0 mm slice has 0.1 mm of room
on its inside and may bind, the 0.6 mm slice has 0.5 mm and will rattle.
Side B's arm is 7.5 mm tall, so a 6 mm band leaves 1.5 mm of the arm
showing above it; judge side B with the 8 mm band table.

The stub: side A (the -X side as it lies on the bed) has the 2.5 mm strip
step in a 6 mm arm; side B has the 4 mm step in a 7.5 mm arm. Its tenon is
8 mm, so it sits in the boom with the boom flat on the desk. Fit a 60/m
offcut and a 144/m offcut of the same LED package, one tier each, and lead
the wires through the notches into the mast channel.

What the owner judges, by eye, seated at a desk with the piece at arm's
length (spec section 6):

- step depth: 2.5 mm against 4 mm
- pixel pitch: 60/m against 144/m, and how far neighbouring pixels blend
- skin thickness: 0.6, 0.8 or 1.0 mm
- band height: 6 mm against 8 mm, and whether the dark bands are dark enough
  with light behind them
- how the layer lines look on a lit face
- how much light passes between tiers
- how much brighter the foot of a band is than its top
- how bright a face is with and without a white card held against the other
  face
- whether the diodes show through the skin from above
- how much of the frame, the strips and the wires shows through the clear
  skin, from each side, lit and unlit
- whether the tiers are bright and even enough with black arms
- whether the frame prints cleanly without supports
- whether the wires pass through the notches in the mast wall
- whether the slice slides on and off easily, and whether it stands in the
  groove without rocking
- whether the tenon is a close fit in the slot

T1 does not test the full-height print.

## After T1

Each result is one value in `spec.json`:

| Result | Key | Now |
|---|---|---|
| 144/m strip chosen | `pitch` | 16.67 (60/m); 6.94 for 144/m |
| 4 mm step chosen | `step_d` and `step_d_b` to 4.0, `arm_h` and `arm_h_b` to 7.5, and `band_h` to 8.0 so the band covers the taller arm | 2.5 in a 6 mm arm |
| Skin | `skin` | 0.8 |
| Band height | `band_h` | 6.0 |
| Wires too tight in the notch | `notch_w` (up to 6.0) | 4.0 deep, as tall as the arm |
| Slice too tight or loose in the groove | `groove_c` | 0.3 each side |
| Tenon too tight or loose in the slot | `slot_c` | 0.2 each side |

Write every script and layer table again, then run the tests. The generator
says which build it cannot make and why; a refused test piece (for example
the 1.0 mm slice once `groove_c` is 0.4) does not stop the others. The
tests that describe the design read `tests/baseline_spec.json`, not
`spec.json`, so they stay green; the tests that read `spec.json` check that
it can be built and that every committed script is the one the generator
writes.

```
python artifacts/sail-lamp/make_sail_lamp.py all
python -m pytest artifacts/sail-lamp/tests -q
```

`--set KEY=VALUE` tries a value without editing the file; a key the spec
does not have is refused. `--layers-only` writes a hat's layer table without
its script.

Then, for each of `frame`, `hat` and `boom`, each in a new empty document:

```
python -m fusionhelper.bundle artifacts/sail-lamp/frame_author.py
python -m fusionhelper.preflight artifacts/sail-lamp/frame_author.bundled.py
python artifacts/sail-lamp/tools/session.py newdoc
python artifacts/sail-lamp/tools/session.py run artifacts/sail-lamp/frame_author.bundled.py
python artifacts/sail-lamp/tools/export_3mf.py artifacts/sail-lamp/out/frame.3mf
```

The generator refuses a combination that cannot be built and says why.

## Status (2026-12-28)

Built in Fusion, each in its own document, none of them saved yet (the owner
saves them): `sail_frame`, `sail_hat`, `sail_boom`, and the test pieces
`sail_t1_frame`, `sail_t1_hat_06`, `sail_t1_hat_08`, `sail_t1_hat_10`.

- Frame and T1 frame stub: every closed-form check within 0.001 %, verdict
  `pass_partial` (constraints, timeline and liveness pass; interference and
  clearance have nothing to check in a one-body part). Rebuilt after the
  owner asked whether the mast could stand on a 2.5 mm edge (it could not;
  the strip steps now stop at the mast's side), and again after the
  whole-branch review: the mast was as tall as the hat and would have held
  it out of its groove, the top arms were closer to a leaning hat than the
  first formula said, and the wire notches were too small for four wires.
- Hat and three T1 slices: built on the first execute; solid within 0.004 %
  and shell within 0.03 % of the closed-form figures; same verdict. The
  slices were built twice (the first slice cut was dimensioned with bare
  numbers, which the verdict warned about).
- Boom: every stage within 0.001 %; same verdict on the second execute (the
  first failed liveness on `bolt_off`, see above).
- 2026-12-30: the owner looked at the hat and found no stripes, because the
  bands were only a table of layer heights. The hat and the slices were
  rebuilt with the bands cut into the model, and the 8 mm band slice became
  a model of its own (`sail_t1_hat_08_band8`). All five built on the first
  execute, verdict `pass_partial` with interference now checked and clean;
  the pieces' volumes add up to the one shell's within 0.01 %. The one-body
  hat document still open in Fusion is superseded by the 21-body one.
- Logs, renders and 3MF files in `out/`.
- Nothing has been printed. T1 comes first.
- Still to write: the plan for the base (deck lid, plinth and hull), after
  test T3 and with the supply, gland and knob in hand; and the plan for the
  firmware, in the `pixelatedleds` repo.
