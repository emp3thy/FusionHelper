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
| `lamp_geom.py` | Where each part sits in the assembled lamp: one rigid move per part, the component each part becomes, the bodies' names and colours, the bolts, and the joints: which faces touch and which stand apart |
| `make_sail_lamp.py` | Writes `<name>_author.py` for one part, or for the whole lamp. Refuses a spec that `check()` faults |
| `parts/` | Hand-written build logic. Edit these, never a generated `*_author.py` |
| `tools/session.py` | Probe Fusion, open a new document, run a bundle, take a render, list the open documents, close a superseded build |
| `tools/closeup.py` | Take a close-up of the active document from a given point and direction. Moves the camera and changes nothing else |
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

Mast, 20 arms, two foot rails and the tenon in one piece, 230 x 307.7 x 13.5 mm,
148 cm3. Black PETG HF, lying on its back: closed side on the bed, open side up,
no supports. The arms are 7 mm tall. The wire channel and the strip steps are
cut 11 mm deep from the open side, so each strip has a seat 11 mm wide with a
2.5 mm lip behind it on the closed side. A step stops at the mast's side, so
the mast keeps both its 3 mm walls from tip to tenon; the strip's four wires
(5 V, ground, data in, data back) reach the channel through a notch in the
wall, 4 mm deep (`notch_w`) and as tall as the arm, which leaves 9.5 mm of
wall under it.

![Arm tips on side B: the wire groove in the open face, and the wall cut away at the tip](out/frame_groove.png)

Every arm and foot rail that carries a strip (20 in all) has a groove in its
open face for the return wire, 2.0 mm tall and 2.5 mm deep (`run_h`, `run_d`),
with 1.25 mm of arm below it and 1.25 mm between it and the seat. It runs from
the wire notch to the arm's tip. For the last 5 mm of the arm (`run_cross`)
the wall between seat and groove is cut away, so the wire from the strip's far
end drops into the groove. The hat's dark band hides it.

To take that picture again, with the frame's document active (these are the
numbers it was taken with, but by an earlier script; this command itself has
not been run):

```
python artifacts/sail-lamp/tools/closeup.py artifacts/sail-lamp/out/frame_groove.png 98 -262 10 0.45 0.55 0.75 45
```

![The foot of the frame: tenon, pilot hole, channel and wire notches](out/frame_foot.png)

The mast stops 3 mm below the hat's outer top (`top_gap`) and the arms stop
4 mm (`tip_gap`)
inside the sail's outline. The tenon is 30 mm wide and has a 2.6 mm pilot hole
for the M3 mast bolt, 10 mm forward of the mast centreline. It is 13.7 mm
long, 0.3 mm less than the plinth and the boom it passes through (6 + 8 mm),
so its foot stops 0.3 mm above the lid and the frame stands on the boom's top
by its foot rails alone (see "Joints" under "The whole lamp").

In the Fusion document the origin is the centre of the mast's top end and the
frame hangs below it along -Y. Arm lengths (`len_01` to `len_11`) come from
the outline: regenerate, do not edit them.

`t1_frame` is the test stub: the bottom three crossbars, 230 x 70.2 x 13.5 mm,
a 7.7 mm tenon and no bolt hole. Side A (-X) has the 2.5 mm step in a 7 mm arm,
side B (+X) the 4 mm step in an 8.5 mm arm. Both sides have the wire groove.

## The hat

![Hat, standing as it prints](out/hat_iso.png)

The sail: one shell, 238 x 17.5 x 302 mm, 0.8 mm skin, 94 cm3 (about 120 g
of PETG), open at the bottom. It prints standing on its bottom edge with no
supports. The outline is fixed art from `sail_geom.outline_pts`, drawn as one
spline; the edge of each face is rounded 4 mm and the solid is hollowed from
the bottom face. Nothing leans past 45 degrees below 286 mm; above that is the
rounded top of the headboard, 15 mm of it, which closes as short bridges and
is not tested before the full print (spec assumption 25).

The bands are part of the model. The shell is built as one body and checked,
then cut at every colour change, so the hat is 21 bodies from the bed up:
`band_01`, `sail_01`, `band_02` and so on, 11 black and 10 clear, coloured in
Fusion. `tools/export_3mf.py` writes them as two parts, `hat_clear`
(65 cm3) and `hat_black` (29 cm3), each already in its place. In the slicer,
load the file as one object with two parts and give each part its filament.
Loading it that way has not been tried in Bambu Studio yet.

The script checks that the pieces add up to the whole shell within 0.01 %. It
measures both by Fusion's most exact integration, because the default one
reads the uncut shell 0.02 % low. It then steps the skin by 0.1 mm and back,
and stops if a piece does not thicken or does not come back.

`out/hat_layers.json` lists the same colour changes by height (0.2 mm
layers), as a check and as a fallback: a one-colour model with a filament
change at each listed height gives the same print. The generator refuses a
spec whose changes do not land on whole layers.

`t1_hat_06`, `t1_hat_08` and `t1_hat_10` are the test slices: the bottom
68 mm of the hat at 0.6, 0.8 and 1.0 mm skin (26, 34 and 43 g).
`t1_hat_08_band9` is the 0.8 mm slice again with 9 mm bands instead of 7.
Each slice is cut into its bands the same way and exported as two parts.

## The boom

![Boom, as it prints](out/boom_iso.png)

The dark bar the sail stands on: 243 x 22.5 x 8 mm, 36 cm3 (about 46 g),
printed underside down, no supports. The hat's skirt drops 5 mm into a groove
1.4 mm wide that follows the hat's rounded corners; the frame's tenon passes
through the slot in the middle (30.4 x 13.9 mm); two 2.6 mm pilot holes, 6 mm
deep, 60 mm either side of the mast, take the M3 bolts that come up through
the deck. The wall between the slot and the groove is 0.7 mm for the slot's
30 mm: the thinnest thing in the assembly.

![The middle of the boom: groove and tenon slot](out/boom_middle.png)

To take that picture again, with the boom's document active and its sketches
and construction planes hidden first, which `closeup.py` does not do (these are
the numbers it was taken with, but by an earlier script; this command itself
has not been run):

```
python artifacts/sail-lamp/tools/closeup.py artifacts/sail-lamp/out/boom_middle.png 0 0 8 0.45 -0.55 0.75 60
```

The groove is placed from the boom's own size (`end_lip`, `side_lip`), so a
longer boom carries its groove with it. `bolt_off` moves the two holes apart
symmetrically, which no whole-body measure can see, so Fusion's liveness
sweep is told to skip it and the script steps it and reads the holes back
instead (`FH bolt_off live` in the log).

## The hull

![Hull, as it prints](out/hull_iso.png)

A small yacht hull, 283.5 x 80 x 46 mm, 90 cm3 (about 115 g), white PETG HF,
printed upright. Apart from the tops of the two round holes in the transom,
which the slicer may support (the owner's choice, 2027-01-01), no downward
face leans past 45 degrees. The
top is flat, 46 mm high all the way round, so the deck lies level with the
rim (the owner's decision, 2027-01-01: a rim that rose to the ends would print
as a run of shallow steps; spec section 5.8). The bow's slope is cut off at
that height, so the bow ends in a flat 8.7 mm wide, 6.5 mm short of the point
it used to rise to. Wall and floor are
2.0 mm. The sides lean in 5.6 degrees towards the bottom, with a 45 degree
chamfer 2.5 mm tall along the bottom edge of the two sides.

It is two bodies, cut at the 15 mm waterline: `hull_under` and
`hull_topsides`. Both are white for now; the slicer can give the underside
another filament without a rebuild. Print them together as one object: the
feet of the two forward board pillars stand partly on each body.

Four posts, 9 mm across, rise from the floor to 42 mm and carry the lid: two
at 28 mm from the stern, 14 mm either side of the centreline, and two at
216 mm, 21 mm either side. An M3 x 14 bolt goes up each one from under the
hull (a 6.5 mm bore to 30.5 mm for the head, a 45 degree cone, then 3.4 mm)
and taps a 2.6 mm pilot hole, 3.4 mm deep, in the underside of the lid. By
calculation a 5.5 mm cap head stops part-way up the cone, 31 mm up, and the
bolt's tip at 45 mm: 3 mm into the pilot, 0.4 mm short of its end.

The supply (167 x 55 x 26 mm) has its bay between 42 and 209 mm from the
stern, on a 3 mm plate. By calculation its lower corners clear the leaning
walls by 0.79 mm aft and 0.82 mm forward, straight across the hull, with 11 mm
under the lid.
By calculation, a 3 mm plate must be about 53 mm wide at the supply's ends,
or bevelled: one the full 55 mm wide would foul the chamfer inside the hull.

## The fittings

![The transom: dial hole to port, plug hole to starboard](out/hull_stern.png)

The owner asked for these three on 2026-12-30, and gave the dial's hole as
7 mm the same day. The other sizes are defaults until the owner confirms the
gland, the potentiometer's body and the board; each is one number in
`spec.json`.

| Fitting | Default | Keys |
|---|---|---|
| Plug cable | 12.5 mm hole for a PG7 cable gland (a lead up to about 6.5 mm across), starboard side of the transom, 8.5 mm off the centreline, 28 mm up | `cord_hole_d`, `cord_y`, `fit_z`, `cord_nut_af` |
| Dial | 7.0 mm hole (the owner's size) for a 16 mm potentiometer with an M7 bush, port side, 10.75 mm off the centreline, 28 mm up | `dial_hole_d`, `dial_y`, `dial_body_d` |
| Controller board | Four pillars 7 mm across with 2.6 mm pilots 8 mm deep for M3 bolts, tops 31 mm up, for a stripboard 44 x 28 mm with holes 3 mm in from each corner | `ctrl_board`, `ctrl_x`, `ctrl_z`, `ctrl_hole_in`, `ctrl_boss_d`, `ctrl_pilot_d`, `ctrl_pilot_l` |

- The Teensy 4.0 has no mounting holes, so the board that carries it (with
  the level shifter and capacitor) is what bolts down. Its aft edge is 212 mm
  from the stern, just forward of the supply.
- The two transom holes are round: 12.5 mm for the gland and 7.0 mm for the
  dial. They were teardrops, so as to print without supports; the owner chose
  round holes on 2027-01-01 and leaves it to the slicer whether their tops
  need supports. The script's check for overhangs leaves these two holes out
  and still covers every other face.
- Fit the gland before the potentiometer: once the pot is in, the gland's nut
  cannot be turned. Hold the nut and turn the gland's body.
- By calculation the nut clears the starboard side by 0.92 mm, the pot's body
  clears the port side by 0.60 mm, and the two are 1.25 mm apart. The 0.60 mm
  is the tightest clearance in the base: try the real pot before a full
  print. An M16 gland's nut does not fit beside the dial.
- A printed hole usually comes out slightly under size: if the pot's bush is
  tight, run a 7 mm drill through the hole.
- There is no hole for the pot's anti-turn tab: snip the tab, or add one.
- Outside, a knob wider than about 20 mm overlaps the gland's flange.
- The PG7 gland grips a lead of 6.5 mm or less. The lamp needs a three-core
  lead with an earth, and common three-core flex is that thick or thicker.
  Measure the lead before printing the hull: choose one that fits, or change
  the gland's sizes in `spec.json` (`cord_hole_d`, `cord_nut_af`).
- The mains lead cannot run straight in: the starboard stern post stands in
  its way. By calculation a 6.5 mm lead runs 5.25 to 11.75 mm off the
  centreline and the post 9.5 to 18.5 mm, so they overlap by 2.25 mm. The
  post's near side is 18.4 mm in from the transom's inner face, and the
  gland's nut and thread take up part of that. End the lead's sheath at the
  gland and take the three cores round the post.
- The port stern post stands behind the pot in the same way: the pot's body
  runs 2.25 to 19.25 mm off the centreline. The pot, its tags and its wires
  have the same 18.4 mm, so check their depth against that.
- The posts have been left where they are for now. Moving the stern pair out
  to about 19.5 mm either side would clear the lead, but means rebuilding the
  hull and the deck; decide it with the gland and the fuse holder in hand.

## The deck

![Deck lid with the plinth, as it prints](out/deck_iso.png)

The lid and the plinth in one body, 270.5 x 75.8 x 10 mm, 88 cm3 (about
112 g), white PETG HF, printed underside down with no supports. The lid is
4 mm thick and rests on the four posts only, its top at 46 mm. The plinth,
176 x 22.5 x 6 mm, runs from 98 mm aft of the mast to 78 mm forward of it and
is turned 12 degrees about the mast (145 mm from the stern), its forward end
to starboard of the bow.

- Through the plinth: the tenon slot, 30.4 x 13.9 mm. The tenon's foot stops
  0.3 mm above the lid.
- Through the lid under the slot: a 3.4 mm hole for the mast bolt, 10 mm
  forward of the mast along the sail, and an 8 x 11 mm hole for the wires,
  under the mast's wire channel: 1.25 mm towards the frame's open side, which
  faces starboard.
- Through both: two 3.4 mm holes for the boom bolts (M3 x 14), 60 mm either
  side of the mast along the sail.
- In the lid's underside: the four pilot holes for the deck bolts, 3.4 mm
  deep, which leaves 0.6 mm of lid above each. The starboard bow one is under
  the plinth; the port bow one and the two at the stern are under open deck.
  By calculation the tip of an M3 x 14 bolt stops 1.0 mm below the deck. Use
  nothing longer: an M3 x 16 would come through the deck where it shows.

![The underside of the lid](out/deck_below.png)

The lid's edge leans with the hull (the owner's decision, 2027-01-01). Until
then the edge was upright and 0.3 mm inside the hull at the lid's underside,
which left 0.7 mm at the sides and about 4 mm at the bow on top.

- Sides: the edge leans out 5.6 degrees, as the hull's sides do, and stands
  0.1 mm inside them at every height. The lid is 0.78 mm wider on top than
  underneath.
- Bow: the end leans forward with the stem, 47 degrees from the deck, 0.1 mm
  from its wall. On top the lid reaches 3.7 mm further forward than
  underneath, to 2.9 mm from the hull's bow end.
- Stern: the end is upright, 0.1 mm from the transom at deck level and about
  1.1 mm at the lid's underside. The transom leans forward over the opening,
  so an edge that followed it could not be lowered in. From above the seam
  is 0.1 mm there too.

The lid still lowers straight in and rests on the four posts. In the
assembled model the least distance from the lid to the hull is 0.090 mm, near
the stern on the port side, and no two bodies overlap; the script stops if
that distance is under 0.05 or over 0.15 mm. The built lid's half widths were
measured 0.5 and 3.5 mm up at three stations, and its ends at the same two
heights, each within 0.003 mm of the figure wanted.

A leaning edge with so small a gap sets the lid's height by its width. Each
0.1 mm that the printed lid is too wide on a side, or the hull's opening too
narrow, holds the lid about 1 mm higher before it reaches the posts. If it
stands proud, ease the edge or raise `lid_fit` in `spec.json` and rebuild the
deck. Not printed.

![The deck at the bow](out/lamp_bow_deck.png)

That picture is `tools/closeup.py out/lamp_bow_deck.png 268 0 46 1 -0.7 0.9 44`
with the lamp's document active.

## The whole lamp

![From the side](out/lamp_side.png)

![From above: the sail turned 12 degrees to starboard](out/lamp_top.png)

All five parts in one Fusion document, placed, named and coloured,
283.5 x 80 x 357 mm. Each part is a component of its own (the owner's request),
so it can be hidden, isolated or moved as one:

| Component | Bodies |
|---|---|
| `hull` | `hull_under`, `hull_topsides` |
| `deck` | `deck` |
| `boom` | `boom` |
| `frame` | `frame` |
| `hat` | The 11 black bands and 10 clear pieces, `band_01` to `band_11` and `sail_01` to `sail_10` |

There are no bodies outside the five. `session.py docs` lists only bodies at
the top level, so it shows this document with none; in Fusion, know it by the
five components in the browser.

Nothing is drawn in it. `tools/export_smt.py` writes each
part's bodies to `out/<part>.smt` from that part's own open document, and the
lamp's script reads the five files and puts each part's bodies in their place
in its component. To change a part, change and build that part, then assemble
the lamp again, in a new empty document.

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

The script checks that there are exactly those five components, each holding
exactly its own bodies; each part's volume against its own build; the height
each part stands at; the distance across every joint (see "Joints" below);
and that all seven bolt holes run on from one part into the next. A deck or hull with its posts in the old place, or a sail turned the
wrong way, stops it. Fusion's interference check then runs over every pair of
bodies, whichever components they are in. On 2026-12-30, with the parts rebuilt
for the 11 mm strip seat, it found no overlap in any of the 325 pairs, and
none again on 2027-01-01 with the flat-topped hull. The
verification block at the end of the script makes the
same check, and it does see bodies inside components: it reported both of two
overlaps made on purpose in a trial document, one within a component and one
between two. The bolts, the supply, the wires and the fittings are not
modelled, so neither check says anything about those.

### Joints

The owner's rule, 2027-01-01: a printed size can be 0.1 mm out, so that much
is built in wherever two parts meet, and no fit is drawn size for size. Each
part stands on one face only, where the two must touch because that is what
holds it up; everywhere else it stands clear. The lamp's script measures
every joint in the assembled model and stops if one is outside its limits:

| Joint | Drawn | Measured, 2027-01-01 |
|---|---|---|
| Lid's edge to the hull, sides and bow | 0.1 mm | 0.090 mm at the nearest point |
| Lid's stern edge to the transom | 0.1 mm at deck level, about 1.1 mm at the underside | The same measurement |
| Lid's underside on the four posts | Touching: what the lid stands on; four bolts pull it down | 0.000 mm |
| Boom's underside on the plinth | Touching: what the boom stands on; two bolts pull it down | 0.000 mm |
| Frame's foot rails on the boom's top | Touching: what the frame stands on; the mast bolt pulls it down | 0.000 mm |
| Tenon's foot to the lid | 0.3 mm | 0.300 mm (foot at 46.3 mm, lid at 46.0 mm) |
| Tenon's sides in the slots through the plinth and the boom | 0.2 mm each side | 0.200 mm (frame to deck) |
| Hat's foot on the floor of the boom's groove | Touching: what the hat stands on, by its own weight | 0.000 mm |
| Hat's wall in the groove | 0.3 mm each side | Not measured in the lamp; the groove's width is checked in the boom's own build |
| Hat round the frame | 1.2 mm or more | Not measured in the lamp; calculated in `sail_geom.py` |
| Boom's forward end over the hull's rim | 6.0 mm | 6.000 mm |
| Bolts through the lid, plinth and posts | 3.4 mm holes for M3: 0.2 mm each side | Not modelled |

Until 2027-01-01 the frame was held by two faces at once: its tenon was as
long as the plinth and the boom together (14 mm), so its foot stood on the
lid while its foot rails lay on the boom's top. Which of the two took it
would have hung on three printed sizes. The tenon is now 13.7 mm.

Two pairs of faces are drawn level and will show whatever the printer is out
by, as a step of a tenth or two: the lid's top with the hull's rim (both at
46 mm) and the boom's sides with the plinth's (both 22.5 mm wide). Neither
stops anything going together. The holes for bought parts are the sizes the
owner or the part gives, with nothing added: 7.0 mm for the dial and 12.5 mm
for the gland (see "The fittings").

![The boom's forward end passing over the hull's starboard edge](out/lamp_boom_gap.png)

The boom's forward end hangs over the hull's starboard edge near the bow. The
design intends it: the plinth carries the boom above the rim. The gap between
them, measured in the assembled model, is 6.0 mm now that the rim is level
with the deck (it was 0.77 mm over the bulwark the hull had until 2027-01-01),
and the script stops if it is under 0.5 mm. To take the picture again, with
the lamp's document active:

```
python artifacts/sail-lamp/tools/closeup.py artifacts/sail-lamp/out/lamp_boom_gap.png 264 -16 52 0.5 -1 0 24
```

## Fixings and assembly

All the bolts are M3 with cap heads up to 5.5 mm across, and cut their own
thread in 2.6 mm pilot holes. The lengths are calculated from `spec.json`;
use a longer bolt only where the table says it fits.

| Bolts | Size | Goes in from | Working |
|---|---|---|---|
| Boom to deck, 2 | M3 x 14 | Under the lid | Through the lid (4 mm) and the plinth (6 mm): 4 mm into a 6 mm pilot. An M3 x 16 would reach the end |
| Mast, 1 | M3 x 12 | Under the lid | Through the lid (4 mm) and the 0.3 mm under the tenon: 7.7 mm into an 11 mm pilot. An M3 x 14 also fits (9.7 mm); an M3 x 16 (11.7 mm) does not |
| Controller board, 4 | M3 x 8 | Above the board, before the lid goes on | Through a 1.6 mm board: 6.4 mm into an 8 mm pilot |
| Deck to hull, 4 | M3 x 14 | Under the hull | From the head's seat at 31 mm to the lid's underside at 42 mm (11 mm): 3 mm into a 3.4 mm pilot |

In this order:

1. Boom onto the plinth, and its two bolts from under the lid.
2. Frame, with its strips and wires fitted, down through the boom and into the
   plinth's slot, open side to starboard. Pass its wires down through the wire
   hole as it goes in: they must be through before the lid goes on. Then the
   mast bolt, from under the lid: it pulls the foot rails down onto the boom,
   and the tenon's foot does not reach the lid.
3. In the hull, the gland first and then the potentiometer (see "The
   fittings").
4. Controller board onto its four pillars. The supply and its plate also go in
   before the lid; how they are held is not settled yet.
5. With the hat off, join the wires and lower the lid onto the four posts. Lay
   the lamp on its side, holding the lid in, and put in the four deck bolts
   from under the hull.
6. Stand it up and lower the hat into the boom's groove, last of all.

## T1 print sheet

Six prints. Beyond them the test needs only the strip offcuts, a controller
and a 5 V supply; the stub has no bolt hole and the boom lies loose on the
desk.

| Print | File | Filament | Orientation |
|---|---|---|---|
| Frame stub | `out/t1_frame.3mf` | Black PETG HF | Closed side down |
| Slice, 0.6 mm skin | `out/t1_hat_06.3mf` | Part `_clear` in translucent clear PETG, part `_black` in black PETG HF | Standing on its skirt |
| Slice, 0.8 mm skin | `out/t1_hat_08.3mf` | As above | Standing |
| Slice, 0.8 mm skin, 9 mm band | `out/t1_hat_08_band9.3mf` | As above | Standing |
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
Side B's arm is 8.5 mm tall, so a 7 mm band leaves 1.5 mm of the arm
showing above it; judge side B with the 9 mm band.

The stub: side A (the -X side as it lies on the bed) has the 2.5 mm strip
step in a 7 mm arm; side B has the 4 mm step in an 8.5 mm arm. Its tenon is
7.7 mm, 0.3 mm less than the boom is tall, so the stub stands on the boom's
top with the boom flat on the desk. Fit a 60/m
offcut and a 144/m offcut of the same LED package, one tier each, and lead
the wires through the notches into the mast channel.

What the owner judges, by eye, seated at a desk with the piece at arm's
length (spec section 6):

- step depth: 2.5 mm against 4 mm
- pixel pitch: 60/m against 144/m, and how far neighbouring pixels blend
- skin thickness: 0.6, 0.8 or 1.0 mm
- band height: 7 mm against 9 mm, and whether the dark bands are dark enough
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
- whether the return wire lies in the groove and drops into it at the arm's tip
- whether the slice passes over a wired arm without catching the wire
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
| 4 mm step chosen | `step_d` and `step_d_b` to 4.0, `arm_h` and `arm_h_b` to 8.5, and `band_h` to 9.0 so the band covers the taller arm | 2.5 in a 7 mm arm |
| Skin | `skin` | 0.8 |
| Band height | `band_h` | 7.0 |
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
old log, and its old slot overlaps nothing.

## Status (2027-01-01)

Last on 2027-01-01 the owner ruled that no two parts may be drawn size for
size: a printed size can be 0.1 mm out, and that much is built in wherever
parts join (spec section 5.9). Every joint was gone through (see "Joints"
under "The whole lamp"). One was at fault: the frame was held by its tenon's
foot and by its foot rails at once. The tenon was shortened by 0.3 mm, the
frame and the T1 frame stub were rebuilt, and the whole lamp assembled again
with every joint measured. The hat, boom, deck and hull did not change:
their scripts differ only in the copy of the spec they carry.

On 2027-01-01 the owner saw that the top of the hull rose in a slight curve,
which an FDM printer would turn into shallow steps, and had it made flat (spec
section 5.8). The hull and the deck were rebuilt and the whole lamp assembled
again. Nothing below the deck changed, and the frame, hat, boom and test
pieces were not rebuilt: their scripts changed only in the copy of the spec
they carry, which lost its three sheer figures.

On 2026-12-30 the frame, hat, boom, deck and test pieces were rebuilt because
the owner asked for a strip seat 11 mm wide and a groove along each arm for
the return wire (spec section 5.7). That makes the frame 1.5 mm deeper and the
arms and bands 1 mm taller; the hat, boom, plinth and tenon slot follow. The
hull's design did not change: it was built again only because its document had
been closed, and every figure agrees with the build before. The whole lamp was
then assembled again from the five parts.

The owner closed most of the Fusion documents on 2027-01-01, between the hull
with round holes and the deck with the leaning edge. Whether the closed ones
were saved is not known here. Every part can be rebuilt from its script, and
the lamp from the solids in `out/*.smt` (not committed). Open and unsaved
after the last build, in the order `session.py docs` lists them:

| Document | Holds | Save as |
|---|---|---|
| 1 | The whole lamp with the upright-edged deck | Superseded: close it |
| 2 | Nothing | Close it |
| 3 | Deck, its edge leaning with the hull | `sail_deck` |
| 4 | The whole lamp with the 14 mm tenon | Superseded: close it |
| 5 | Frame with the 13.7 mm tenon | `sail_frame` |
| 6 | T1 frame stub with the 7.7 mm tenon | `sail_t1_frame` |
| 7 | The whole lamp, as 8 but before the joints were all measured | Close it |
| 8 | The whole lamp, five components (listed with no bodies) | `sail_lamp` |

Verified in Fusion: all eleven current builds have the verdict `pass_partial`, with
every check that applies passing (the logs are in `out/`). In the lamp, each
part's volume agrees with its own build's within 0.001 %, all seven bolt holes
line up, and no two bodies overlap.

Not verified: nothing has been printed; the two-part 3MF files (hat and
slices) have not been loaded in Bambu Studio; and whether the wire fits the
groove, and stays hidden behind the band, is for T1.

How it got here, oldest first (figures and names are those of the day):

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
  a model of its own (`sail_t1_hat_08_band8`, since replaced by
  `sail_t1_hat_08_band9`). All five built on the first
  execute, verdict `pass_partial` with interference now checked and clean;
  the pieces' volumes add up to the one shell's within 0.01 %.
- 2026-12-30: the hull and the deck lid were drawn before test T3, at the
  owner's request, and the plug hole, the dial hole and the controller
  board's pillars were added. Verdict `pass_partial` for both: every check
  that applies passes.
- 2026-12-30: the whole lamp was assembled in one document on the first
  execute, verdict `pass_partial`: constraints, timeline and interference
  pass; liveness is off because the document has no parameters. Every part's
  volume is within 0.02 % of its own build's, and no two bodies overlap.
- 2026-12-30, after the whole-branch review: the hull was rebuilt with the
  deck bolts' bores at 30.5 mm, because at 31 mm an M3 x 14 bolt ran out of
  pilot before its head seated, and with the dial's hole at 7.0 mm, the
  owner's size. The deck did not change. The lamp was then assembled again
  with each part as its own component, at the owner's request. Each was right
  on the first execute, verdict `pass_partial`.
- 2026-12-30: rebuilt for the 11 mm strip seat and the wire grooves: the
  frame 1.5 mm deeper, the arms and bands 1 mm taller, and the hat, boom,
  plinth and tenon slot to match.
- 2027-01-01: the hull's top made flat, as above. The first try kept a point
  at the bow by moving the stem 4.5 mm forward; the forward board pillars then
  stood lower, where the sides are closer, and the hull built that way failed
  its parameter-edit check (moving those pillars broke one of them). The top
  was sliced flat instead, with the stem as drawn: verdict `pass_partial` on
  that build, and on the deck and the lamp on their first executes.
- 2027-01-01, last: the deck's edge made to lean with the hull, 0.1 mm from
  it, at the owner's request. The first execute built the lid correctly and
  stopped in a new measurement of mine, which looked for the lid's far end
  within 100 mm; the second passed (`pass_partial`). The lamp was assembled
  again on its first execute: no overlaps, deck to hull 0.090 mm. The hull
  was not rebuilt: `lid_fit` does not enter its geometry.
- 2027-01-01, later: the transom's two holes made round at the owner's
  request. The hull was rebuilt (verdict `pass_partial`, first execute; holes
  measured 12.5 and 7.0 mm at the drawn centres) and the lamp assembled again
  with no overlaps. The deck was not rebuilt. The other parts' scripts changed
  only in the shared overhang check they carry, which gained an option that
  they do not use.

- 2027-01-01, last of all: the tenon shortened to 13.7 mm (7.7 mm on the
  stub) so that the frame stands on the boom alone, after the owner ruled
  that nothing may be drawn size for size. Frame and stub: verdict
  `pass_partial` on the first execute each. The lamp was assembled twice,
  the second time with a measurement across every joint added; both passed
  on the first execute, with no overlaps.

What comes next:

- Logs, renders and 3MF files are in `out/`. T1 is the first print; any test
  piece printed from an earlier file is superseded.
- The owner has given the dial's hole as 7 mm, but has not yet confirmed the
  gland, the potentiometer's body or the board.
- Still to do on the base, after test T3 and with the parts in hand: the fuse
  holder, the earth bond, the vents, the aluminium plate and how it and the
  supply are held, the connector in the mast wires, whether the deck bolts
  tap the lid or go into heat-set inserts, whether the stern posts move
  outboard to clear the mains lead, and the fittings' real sizes. If
  T3 fails, the hull is redrawn for the squarer fallback supply; the deck's
  plinth and holes carry over.
- Still to write: the plan for the firmware, in the `pixelatedleds` repo.
