# Gear art, 250 mm (rev 1)

Kinetic wall piece: gears turning for their own sake. One N20 gearmotor
behind the centre turns a sun gear; three planets on fixed posts carry the
motion to a ring gear, and the ring's outer teeth drive seven gears around
it. Two things sit on a second layer in front: a 48-tooth slow wheel and a
nautilus pair whose driven half speeds up and slows down every turn.

![front view](preview.png)

`preview.gif` shows it turning.

**Status: not yet run in Fusion and not printed.** The layout is proven
numerically (below); the build script has only been through the offline
gate with public 2022 API stubs. See "Open risks".

## Train

| Gear | Teeth | Speed at 25 rpm motor |
|---|---|---|
| sun (on the motor) | 18 | 25 rpm |
| planets ×3 (fixed posts) | 21 | 21 rpm |
| ring | 60 inside / 72 outside | 7.5 rpm |
| A, F, G, D, C | 39, 34, 32, 30, 24 | 14 to 22 rpm |
| H, B, B2 (B drives B2) | 20, 19, 29 | 19 to 28 rpm |
| slow wheel (12T pinion on D) | 48 | 4.5 rpm |
| nautilus pair (on C) | 35 each | 11 to 45 rpm, averaging 22 |

Module 1.5, 25° pressure angle, 0.15 mm thinning per gear. The inline
speed knob scales all of it by roughly 3:1.

## Parts to print (31 bodies)

- `face_plate`: Ø250 plate with rim, 13 posts, bosses and the ring rail.
  One piece on a 256 mm bed.
- 16 gears: `sun`, `planet_1..3`, `ring`, `gear_a/b/b2/c/d/f/g/h`,
  `slow_wheel`, `nautilus_1/2`. All print flat with no supports. `gear_c`
  has a hex hub that carries `nautilus_1`; `gear_d` has the pinion on top.
- `planet_bridge`: three-arm plate that retains sun, planets and ring.
- `cap_low_1..6`, `cap_high_1..4`: Ø12 hub caps.
- `drive_key`: hex with a D bore, the sacrificial link between motor shaft
  and sun. Reprint it if it strips.
- `motor_can` and `motor_cradle` (TPU if you have it, else PLA): Ø90 rear
  can that holds the motor, spaces the plate 40 mm off the wall and has
  the hanging keyhole.

## Hardware

- N20 gearmotor, 6 V, about 30 rpm, 3 mm D-shaft
- inline USB PWM speed controller, DPDT on-off-on switch, USB cable
- 16 × M3×10 button-head screws (self-tapping into Ø2.7 printed pilots)

No bearings: every gear runs on a Ø7 printed post with 0.4 mm clearance.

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

Tooth geometry, centres and outlines are fixed constants from
`gen_layout.py`. The 14 user parameters drive the Z stack: plate, gear
and layer thicknesses, the gap between layers, axial float, rim height,
can depth and the motor cradle position.

## What the layout check proves

`gen_layout.py` exits non-zero unless all of these hold:

- all 16 meshes at the assembled pose: zero overlap, 0.10 to 0.15 mm
  flank gap
- line-of-action tip interference margins and contact ratio (1.41 to
  1.62) for every mesh
- nautilus pair rolled through a full cycle in 720 steps: the raw pair
  overlaps by up to 5 mm² near the step, so `nautilus_2` has everything
  `nautilus_1` sweeps through removed (0.5 % of its area); after that the
  overlap is zero
- no two non-meshing rotors on a layer closer than 1.2 mm (tightest is
  2.9 mm); nothing rotating passes r = 120 mm (furthest is 115.5 mm)
- the two tall idler posts pass between the layer-1 gears
- every window and hole stays inside its own gear

## Open risks

- **Offline gate.** This session had no Fusion install, so the gate ran
  against the public `adsk` 2.0.12157 stubs. It reports three pyright
  errors and no lint findings. Two are inside the build kit and fire
  identically on `artifacts/biscuits/choc_author.bundled.py`, which ran
  green; the third is `MoveFeatures.createInput2`, which those stubs
  predate and `or3_build.py` uses live. Re-run preflight against the real
  stubs before executing.
- **Motor dimensions are from memory.** Cradle pocket 12.2 × 10.2 mm,
  body length 34 mm, shaft 3 mm D with a 2.6 mm flat. Measure the motor
  in hand and adjust `cradle_seat`, `can_d` and `KEY_BORE` if it differs.
- **Nautilus drive through the step** is geometric only. Whether the
  driven gear carries smoothly across it, in both directions, needs a
  print.
- **Tooth tips are about 0.5 mm wide** on the 12-tooth pinion (the
  narrowest). Fine on a 0.4 mm nozzle with variable-width perimeters.
- **Depth.** 26 mm in front of the plate plus the 40 mm can.

Left for a later revision: front window and bezel, a mount for the
reversing switch, a desk foot.
