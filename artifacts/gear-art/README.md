# Gear art, 250 mm (rev 4 proposal: Astrolabe)

Kinetic wall piece: gears turning for their own sake. Two N20 gearmotors
each drive their own train, each with its own speed knob and reversing
switch, and no code.

- **Motor B**, at the bottom, turns a 16-tooth pinion inside a 144-tooth
  ring that runs round the whole rim. The ring spins five idlers inside
  it, and a tall pinion on the largest idler turns the halo, a 96-tooth
  open wheel on the front layer.
- **Motor A**, just below left of centre, turns a 40-tooth centre wheel
  with five satellites round it, and a 60-tooth slow wheel on the middle
  layer.
- The centre wheel, slow wheel and halo share one post at the centre.

![front view](astrolabe.png)

**Status of revision 4: layout checked; the ring test parts are built
in Fusion; nothing printed.** `gen_astrolabe.py` holds the detailed
layout: the stack heights, posts and caps, the two retaining bars, the
ring's rail, six guide pads and keepers, and the rear housing with its
control bay. It exits non-zero unless every check passes and writes
`astrolabe_data.py` and `astrolabe.png`. The whole piece is 44 printed
parts and 29 M3 screws.

`astrolabe_part.py` is the Fusion script. So far it builds the test set,
25 bodies: `face_plate` (complete, with every post, pad and screw hole),
`outer_ring`, `keeper_1..6`, motor B's back-layer gears (`drive_pinion_b`
with `drive_key_b`, `idler_1..5`, `follower_b`; `idler_5` carries the
tall pinion) and `cap_low_1..9`. With those on their posts the pinion can
be turned by hand to feel the ring and the whole of motor B's back layer. The ring touches the plate only on
narrow ridges: one circular ridge under it, chamfered to a 0.6 mm crest,
and a 1.2 mm upright rib on each of the six guide blocks at the rim. The
ring's two outer edges carry a 0.5 mm chamfer, so the first printed
layer's flare cannot use up the 0.25 mm gap to the ribs. The script
passed the offline gate (0 errors, 0 lint findings) and built on its
first execute (`astrolabe_author.bundled.log`): 25 bodies, constraints,
timeline, interference and liveness (all 13 parameters, 600 s budget)
pass, bounding box 250 x 250 x 35 mm, 514 s. Motor A's gears, the slow wheel, the halo,
the bars, the upper caps and the rear housing are not in the script yet;
they wait on the test print.

Bearings: the design is all printed, gears on 7 mm printed posts. That
bore takes a 687ZZ bearing (7 x 14 x 5 mm), so any gear can later be
reprinted with a bearing pocket without changing the plate. The ring is
the exception; putting it on rollers needs a different plate.

```
python artifacts/gear-art/gen_astrolabe.py                 # needs shapely, matplotlib
python artifacts/gear-art/export_astrolabe.py <out.html>   # the design page
python artifacts/gear-art/make_astrolabe.py                # -> astrolabe_author.py
python -m fusionhelper.bundle artifacts/gear-art/astrolabe_author.py
python -m fusionhelper.preflight artifacts/gear-art/astrolabe_author.bundled.py
```

Then execute the bundled file in an EMPTY Fusion document.
`python artifacts/gear-art/fusion_export.py <out_dir>` exports every
body of the active design as STL and prints each file's size.

The ring has no axle. It rests on a narrow ridge and runs inside six
ribs on the rim with 0.25 mm radial clearance, and its teeth are thinned
by 0.35 mm so the meshes allow 0.54 mm before closing up. That fit is the main risk: print
the plate and the ring first and check the ring turns freely.

Files from earlier revisions are still here and are superseded:
`gen_layout.py` / `gearart_data.py` / `page_template.html` /
`export_page.py` / `preview.png` / `preview.gif` (revision 3, planetary
centre and nautilus pair; its tooth geometry functions are still used), `gearart_part.py` /
`gearart_author.py` / `make.py` (the revision 2 Fusion script, which no
longer matches any current data: **do not run `make.py`**), and
`alt_layouts.py` / `alt_engine.py` / `export_alts.py` /
`alts_template.html` (the three-way comparison that Astrolabe was chosen
from; `alt_layouts.astrolabe()` is still the source of the gear layout).

# Revision 2 (superseded)

**Status of revision 2: built in Fusion, not printed.** The bundled
script passed the offline gate against the real Autodesk stubs (0 errors,
0 lint findings) and ran green on its first execute
(`gearart_author.bundled.log`): 34 bodies, constraints, timeline and
interference all pass, bounding box 250 × 250 × 66 mm. Liveness is `warn`:
the 240 s budget ran out after 2 of 15 parameters, so 13 are untested.
The build and verify took 737 s. See "Open risks".

## Trains

| Gear | Motor | Teeth | Speed at 25 rpm motor |
|---|---|---|---|
| sun (on motor A) | A | 18 | 25 rpm |
| planets ×3 (fixed posts) | A | 21 | 21 rpm |
| ring | A | 60 inside / 72 outside | 7.5 rpm |
| A, F, G, D, C | A | 39, 34, 32, 30, 24 | 14 to 22 rpm |
| H, B, B2 (B drives B2) | A | 20, 19, 29 | 19 to 28 rpm |
| slow wheel (12T pinion on D) | A | 48 | 4.5 rpm |
| nautilus 2 (on motor B) | B | 35 | 25 rpm |
| nautilus 1 (driven) | B | 35 | 12.5 to 50 rpm, averaging 25 |

Module 1.5, 25° pressure angle, 0.15 mm thinning per gear. Each inline
speed knob scales its own train by roughly 3:1.

## Parts to print (34 bodies)

- `face_plate`: Ø250 plate with rim, 12 posts, bosses, the ring rail and
  the bushing tube for motor B's shaft. One piece on a 256 mm bed.
- 16 gears: `sun`, `planet_1..3`, `ring`, `gear_a/b/b2/c/d/f/g/h`,
  `slow_wheel`, `nautilus_1/2`. All print flat with no supports. `gear_c`
  has a round spacer collar on top; `gear_d` has the pinion on top.
- `planet_bridge`: three-arm plate that retains sun, planets and ring.
- `cap_low_1..6`, `cap_high_1..4`: Ø12 hub caps. One of the high caps
  screws into motor B's drive shaft and turns with it.
- `drive_key`: hex with a D bore, the sacrificial link between motor A's
  shaft and the sun. Reprint it if it strips.
- `drive_shaft_b`: Ø10 journal with a D bore at the motor end and a hex
  for `nautilus_2` at the other. Print it hex-down. Also sacrificial.
- `motor_can` and `motor_cradle`: Ø90 rear can for motor A. Spaces the
  plate 40 mm off the wall and has the hanging keyhole.
- `motor_pod` and `pod_cradle`: Ø42 rear pod for motor B, the same depth.
- Cradles in TPU if you have it, else PLA.

## Hardware

- 2 × N20 gearmotor, 6 V, about 30 rpm, 3 mm D-shaft
- 2 × inline USB PWM speed controller, 2 × DPDT on-off-on switch
- two-port USB charger and two cables
- 18 × M3×10 button-head screws (self-tapping into Ø2.7 printed pilots)

No bearings: every gear runs on a Ø7 printed post with 0.4 mm clearance.
The piece also runs with only motor A fitted.

## Rebuild

```
python artifacts/gear-art/gen_layout.py     # needs shapely, matplotlib, pillow
python artifacts/gear-art/make.py
python -m fusionhelper.bundle artifacts/gear-art/gearart_author.py
python -m fusionhelper.preflight artifacts/gear-art/gearart_author.bundled.py
```

Then execute the bundled file in an EMPTY Fusion document (the script
refuses to run otherwise, so a retried request cannot double-build).
`gearart_data.py` and `gearart_author.py` are generated but committed, so
the first step is only needed after changing the layout.

`python artifacts/gear-art/export_page.py <out.html>` builds the
interactive preview page (the published design artifact) from
`page_template.html` and the generated layout.

Tooth geometry, centres and outlines are fixed constants from
`gen_layout.py`. The 15 user parameters drive the Z stack: plate, gear
and layer thicknesses, the gap between layers, axial float, rim height,
can depth, the motor cradle position and the drive shaft's D-bore depth.

## What the layout check proves

`gen_layout.py` exits non-zero unless all of these hold:

- all 16 meshes at the assembled pose: zero overlap, 0.10 to 0.15 mm
  flank gap
- line-of-action tip interference margins and contact ratio (1.41 to
  1.62) for every circular mesh
- nautilus pair rolled through a full cycle in 720 steps: the raw pair
  overlaps by up to 5 mm² near the step, so `nautilus_2` has everything
  `nautilus_1` sweeps through removed (0.5 % of its area); after that the
  overlap is zero
- no two non-meshing rotors on a layer closer than 1.2 mm (tightest is
  2.9 mm); nothing rotating passes r = 120 mm (furthest is 115.5 mm)
- the slow wheel's tall post and motor B's bushing tube pass between the
  layer-1 gears (the tube clears them by 3.0 mm)
- motor B's pod clears the centre can by 6 mm, and its two screws clear
  every boss, the tube and the ring rail
- every window and hole stays inside its own gear

## Open risks

- **Motor dimensions are from memory.** Cradle pocket 12.2 × 10.2 mm,
  body length 34 mm, shaft 3 mm D with a 2.6 mm flat, 10 mm long. Measure
  the motor in hand and adjust `cradle_seat`, `can_d`, `shaft_grip` and
  `KEY_BORE` if it differs.
- **Motor B's drive shaft is held on the motor by push fit alone.** It
  cannot fall out backwards, but nothing except the D-bore's grip stops
  it walking forwards. Normal for N20 wheels; untested here.
- **Nautilus drive through the step** is geometric only. Whether the
  driven gear carries smoothly across it, in both directions, needs a
  print.
- **Tooth tips are about 0.5 mm wide** on the 12-tooth pinion (the
  narrowest). Fine on a 0.4 mm nozzle with variable-width perimeters.
- **Depth.** 26 mm in front of the plate plus the 40 mm can and pod.

Left for a later revision: front window and bezel, mounts for the two
knobs and switches, a desk foot.

## Revision history

- **Rev 1**: one motor. `gear_c` carried a hex hub that drove
  `nautilus_1`, so the nautilus pair was locked to the main train.
- **Rev 2**: two motors. The fixed post under `nautilus_2` became a
  bushing tube with motor B's shaft in it; `gear_c` keeps only a spacer
  collar; `motor_pod`, `pod_cradle` and `drive_shaft_b` added.
- **Rev 3** (proposal only): 12 + 9 gears over three layers, a crown
  wheel, motor B's own seven-gear cluster, one rear housing.
- **Rev 4** (proposal): the Astrolabe layout, chosen from three
  alternatives. Outer ring, shared centre post, new rear housing.
