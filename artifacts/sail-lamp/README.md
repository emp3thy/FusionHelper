# Sail lamp

A desk lamp shaped like a tiered ship's sail, after Portsmouth's Sails of the
South. An LED strip lies along the foot of every tier and shines up inside a
one-piece translucent sail (the "hat") that lowers over a wired frame and
stands in a groove round a boom. Design:
`docs/superpowers/specs/2026-12-25-sail-lamp-design.md`. Design page:
`design/index.html`.

This folder holds the sail assembly (frame, hat and boom), the base (hull and
deck lid), the whole lamp put together from those five parts, and the pieces
for test T1. The base's remaining fittings and the firmware are separate work.

![The whole lamp](out/lamp_iso.png)

## How the pieces fit

```
spec.json -> *_geom.py ---> make_sail_lamp.py -> <name>_author.py -> bundle -> gate -> Fusion
(the one     (tables and     (+ parts/common_part.py,   (generated)
 design)      checks)          parts/<part>_part.py)
```

| File | What |
|---|---|
| `spec.json` | Every number of the design. Change it here |
| `sail_geom.py` | Pure geometry: the outline, the rows of arms, pixel counts, clearances, the colour-change table, closed-form volumes, and `check()`, which says why a spec cannot be built |
| `hull_geom.py` | The same for the base: the hull's lines, the lid, posts, plinth, holes and board pillars, the supply's clearances, and its own `check()` |
| `lamp_geom.py` | Where each part sits in the assembled lamp: one rigid move per part, the bodies' names and colours, the bolts |
| `make_sail_lamp.py` | Writes `<name>_author.py` for one part, or for the whole lamp. Refuses a spec that `check()` faults |
| `parts/` | Hand-written build logic. Edit these, never a generated `*_author.py` |
| `tools/session.py` | Probe Fusion, open a new document, run a bundle, take a render, list the open documents, close a superseded build |
| `tools/export_3mf.py` | Export the active document as one 3MF and check its volume |
| `tools/export_smt.py` | Write one part's solid bodies to a file, for the whole lamp |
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
`sail_geom.py` (`hull_geom.py` for the hull and deck): volumes after each stage, the bounding box, where the pilot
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

## The hull

![Hull, as it prints](out/hull_iso.png)

A small yacht hull, 290 x 80 x 53 mm, 93 cm3 (about 118 g), white PETG HF,
printed upright with no supports: no downward face leans past 45 degrees. The
side is 46 mm high at its lowest and 53 mm at the bow. Wall and floor are
2.0 mm. The sides lean in 5.6 degrees towards the bottom, with a 45 degree
chamfer 2.5 mm tall along the bottom edge of the two sides.

It is two bodies, cut at the 15 mm waterline: `hull_under` and
`hull_topsides`. Both are white for now; the slicer can give the underside
another filament without a rebuild. Print them together as one object: the
feet of the two forward board pillars stand partly on each body.

Four posts, 9 mm across, rise from the floor to 42 mm and carry the lid: two
at 28 mm from the stern, 14 mm either side of the centreline, and two at
216 mm, 21 mm either side. An M3 x 14 bolt goes up each one from under the
hull (a 6.5 mm bore to 31 mm for the head, a 45 degree cone, then 3.4 mm) and
taps a 2.6 mm pilot hole, 3.4 mm deep, in the underside of the lid.

The supply (167 x 55 x 26 mm) has its bay between 42 and 209 mm from the
stern, on a 3 mm plate. Its lower corners clear the leaning walls by 0.79 mm
aft and 0.82 mm forward, measured across the hull, with 11 mm under the lid.
By calculation, a 3 mm plate must be about 53 mm wide at the supply's ends,
or bevelled: one the full 55 mm wide would foul the chamfer inside the hull.

## The fittings

![The transom: dial hole to port, plug hole to starboard](out/hull_stern.png)

The owner asked for these three on 2026-12-30. The sizes are defaults until
the owner confirms the gland, the potentiometer and the board; each is one
number in `spec.json`.

| Fitting | Default | Keys |
|---|---|---|
| Plug cable | 12.5 mm hole for a PG7 cable gland (a lead up to about 6.5 mm across), starboard side of the transom, 8.5 mm off the centreline, 28 mm up | `cord_hole_d`, `cord_y`, `fit_z`, `cord_nut_af` |
| Dial | 7.2 mm hole for a 16 mm potentiometer with an M7 bush, port side, 10.75 mm off the centreline, 28 mm up | `dial_hole_d`, `dial_y`, `dial_body_d` |
| Controller board | Four pillars 7 mm across with 2.6 mm pilots 8 mm deep for M3 bolts, tops 31 mm up, for a stripboard 44 x 28 mm with holes 3 mm in from each corner | `ctrl_board`, `ctrl_x`, `ctrl_z`, `ctrl_hole_in`, `ctrl_boss_d`, `ctrl_pilot_d`, `ctrl_pilot_l` |

- The Teensy 4.0 has no mounting holes, so the board that carries it (with
  the level shifter and capacitor) is what bolts down. Its aft edge is 212 mm
  from the stern, just forward of the supply.
- The two transom holes are teardrops, round below and closing to a point
  above at 45 degrees, so they print without supports. The gland's flange and
  the dial's washer cover the point.
- Fit the gland before the potentiometer: once the pot is in, the gland's nut
  cannot be turned. Hold the nut and turn the gland's body.
- By calculation the nut clears the starboard side by 0.85 mm, the pot's body
  clears the port side by 0.51 mm, and the two are 1.25 mm apart. The 0.51 mm
  is the tightest clearance in the base: try the real pot before a full
  print. An M16 gland's nut does not fit beside the dial.
- There is no hole for the pot's anti-turn tab: snip the tab, or add one.
- Outside, a knob wider than about 20 mm overlaps the gland's flange.

## The deck

![Deck lid with the plinth, as it prints](out/deck_iso.png)

The lid and the plinth in one body, 266.5 x 74.6 x 10 mm, 86 cm3 (about
109 g), white PETG HF, printed underside down with no supports. The lid is
4 mm thick and rests on the four posts only, its top at 46 mm. The plinth,
180 x 21 x 6 mm, is turned 12 degrees about the mast (145 mm from the stern),
its forward end to starboard of the bow.

- Through the plinth: the tenon slot, 30.4 x 12.4 mm. The tenon stands on
  the lid.
- Through the lid under the slot: a 3.4 mm hole for the mast bolt, 10 mm
  forward of the mast along the sail, and an 8 x 9.5 mm hole for the wires,
  1.25 mm towards the frame's open side, which faces starboard.
- Through both: two 3.4 mm holes for the boom bolts (M3 x 14), 60 mm either
  side of the mast along the sail.

![The underside of the lid](out/deck_below.png)

The lid sits 0.29 to 0.30 mm inside the hull on each side, measured on both
parts at the lid's underside. Its ends stop 0.3 mm inside the end walls. The
transom leans forward and the lid drops straight in, so the gap to the
transom is about 1.0 mm at deck level and 1.9 mm at the lid's underside.

## The whole lamp

![From the side](out/lamp_side.png)

![From above: the sail turned 12 degrees to starboard](out/lamp_top.png)

All five parts in one Fusion document, placed, named and coloured: 26 bodies,
290 x 80 x 356 mm. Nothing is drawn in it. `tools/export_smt.py` writes each
part's bodies to `out/<part>.smt` from that part's own open document, and the
lamp's script reads the five files and moves each part to its place. To change
a part, change and build that part, then assemble the lamp again.

With the five parts open in Fusion:

```
python artifacts/sail-lamp/tools/export_smt.py hull artifacts/sail-lamp/out/hull.smt
python artifacts/sail-lamp/tools/export_smt.py deck artifacts/sail-lamp/out/deck.smt
python artifacts/sail-lamp/tools/export_smt.py boom artifacts/sail-lamp/out/boom.smt
python artifacts/sail-lamp/tools/export_smt.py frame artifacts/sail-lamp/out/frame.smt
python artifacts/sail-lamp/tools/export_smt.py hat artifacts/sail-lamp/out/hat.smt
python artifacts/sail-lamp/make_sail_lamp.py lamp
python -m fusionhelper.bundle artifacts/sail-lamp/lamp_author.py
python -m fusionhelper.preflight artifacts/sail-lamp/lamp_author.bundled.py     # must exit 0
python artifacts/sail-lamp/tools/session.py newdoc
python artifacts/sail-lamp/tools/session.py run artifacts/sail-lamp/lamp_author.bundled.py
```

If several open documents hold the same part, the last one listed by
`session.py docs` is taken, and the tool says so. The `.smt` files are not
committed. The volumes the lamp expects come from each part's log in `out/`:
after rebuilding a part, copy its `<name>_author.bundled.log` to
`out/<part>.log` before generating the lamp's script.

The script checks each part's volume against its own build, the height each
part stands at, and that all seven bolt holes run on from one part into the
next; a deck or hull with its posts in the old place, or a sail turned the
wrong way, stops it. Fusion's interference check then runs over every pair of
bodies. On 2026-12-30 it found no overlap in any of the 325 pairs. The bolts,
the supply, the wires and the fittings are not modelled, so it says nothing
about those.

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

## Base print sheet

For a fit check of the base, apart from T1. Check the potentiometer against
the transom's clearances first (see "The fittings").

| Print | File | Filament | Orientation |
|---|---|---|---|
| Hull | `out/hull.3mf` | White PETG HF, both bodies, as one object | Upright, flat bottom down |
| Deck lid and plinth | `out/deck.3mf` | White PETG HF | Underside down, plinth up |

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
| Tenon too tight or loose in the slot | `slot_c`; it also sets the slot in the deck's plinth, so rebuild the deck as well as the boom | 0.2 each side |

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

Then, for each of `frame`, `hat` and `boom`, and for `deck` too if `slot_c`
changed, each in a new empty document:

```
python -m fusionhelper.bundle artifacts/sail-lamp/frame_author.py
python -m fusionhelper.preflight artifacts/sail-lamp/frame_author.bundled.py
python artifacts/sail-lamp/tools/session.py newdoc
python artifacts/sail-lamp/tools/session.py run artifacts/sail-lamp/frame_author.bundled.py
python artifacts/sail-lamp/tools/export_3mf.py artifacts/sail-lamp/out/frame.3mf
```

The generator refuses a combination that cannot be built and says why.

Copy each rebuilt part's new log, `<name>_author.bundled.log`, to
`out/<part>.log`, then assemble the lamp again (see "The whole lamp"). The
lamp cannot tell that a deck was left out: an old deck still matches its own
old log, and its tighter slot overlaps nothing.

## Status (2026-12-30)

Built in Fusion, each in its own document, none of them saved yet (the owner
saves them): `sail_frame`, `sail_hat`, `sail_boom`, `sail_hull`, `sail_deck`,
the whole lamp `sail_lamp`, and the test pieces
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
- 2026-12-30: the hull and the deck lid were drawn before test T3, at the
  owner's request, and the plug hole, the dial hole and the controller
  board's pillars were added. Verdict `pass_partial` for both: every check
  that applies passes.
- 2026-12-30: the whole lamp was assembled in one document on the first
  execute, verdict `pass_partial`: constraints, timeline and interference
  pass; liveness is off because the document has no parameters. Every part's
  volume is within 0.02 % of its own build's, and no two bodies overlap.
- Logs, renders and 3MF files in `out/`.
- Nothing has been printed. T1 comes first.
- The owner has not yet confirmed the gland, the potentiometer or the board.
- Still to do on the base, after test T3 and with the parts in hand: the fuse
  holder, the earth bond, the vents, the aluminium plate and how it and the
  supply are held, the connector in the mast wires, whether the deck bolts
  tap the lid or go into heat-set inserts, and the fittings' real sizes. If
  T3 fails, the hull is redrawn for the squarer fallback supply; the deck's
  plinth and holes carry over.
- Still to write: the plan for the firmware, in the `pixelatedleds` repo.
