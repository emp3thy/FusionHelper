# Gear art, 250 mm (rev 2, two motors)

Kinetic wall piece: gears turning for their own sake. Two N20 gearmotors
each drive their own train, each with its own speed knob and reversing
switch, and no code.

- **Motor A**, behind the centre, turns a sun gear; three planets on fixed
  posts carry the motion to a ring gear, and the ring's outer teeth drive
  seven gears around it. One of those carries a pinion that turns a
  48-tooth slow wheel on a second layer in front.
- **Motor B**, behind the left-hand nautilus, turns it directly. Its
  partner speeds up and slows down every turn. The pair sits on the front
  layer and shares no mesh with motor A's train.

![front view](preview.png)

`preview.gif` shows it turning, with motor B running backwards at 0.6 of
motor A's speed.

> **Work in progress: revision 3 layout proposal.** `gen_layout.py`,
> `gearart_data.py`, the previews and the page generator now describe a
> revision 3 proposal that is awaiting sign-off: motor A drives 12 gears,
> motor B drives 9, over three layers (a 92-tooth crown wheel on a third
> layer, and a seven-gear cluster for motor B), with one rear housing
> that holds both motors, a control bay (a PWM speed board and a DPDT
> direction switch per motor) and a USB-C power inlet. `gearart_part.py`,
> `gearart_author.py` and the rest of this README still describe
> revision 2. **Do not run `make.py` or build until the part script is
> updated to match**; the data and the script disagree.

> **Three alternative layouts are also on the table.** `alt_layouts.py`
> defines Astrolabe (motor B turns a 144-tooth ring round the rim, motor
> A the centre), Twin Orbits (two planetary sets and a shared centre
> post) and Yin and Yang (two three-speed heads with tails), built with
> the small layout engine in `alt_engine.py`. They are concept level:
> meshes, same-layer clearances, post columns, reach and motor positions
> are checked, but posts, caps, bars and the housing are not designed.
> `python artifacts/gear-art/alt_layouts.py [preview_dir]` runs the
> checks; `python artifacts/gear-art/export_alts.py <out.html>` builds
> the comparison page (from `alts_template.html`) and
> `gear-layouts.json` beside it. No layout has been chosen yet.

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
