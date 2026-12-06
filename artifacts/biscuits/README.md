# Dangly biscuit ornaments

Three printable biscuit characters modelled from shop photos (2026-11-22):
a round jam sandwich, a pink wafer and a custard cream. Each has two
6.5 mm sockets in its bottom edge for rope legs, two biscuit feet with
piped-cream tops, and two optional printed octagonal legs.

All three print flat, face up. Every colour is its own flush body
(inlay depth `inlay_d`, 0.6 mm) so filaments can be assigned per body.

| File | Role |
|---|---|
| `common.py` | shared art generators and Fusion helpers (feet, legs, sockets, inlays) |
| `jammie_part.py`, `wafer_part.py`, `custard_part.py` | one biscuit each |
| `make.py` | concatenates `common.py` + part into `<name>_author.py` |
| `<name>_author.bundled.py` | the artifact that ran in Fusion (kit + stub) |
| `<name>_author.bundled.log` | build output and `FH_VERDICT1` |
| `ctl.py` | session utilities: probe, undo, newdoc, paint, shot |
| `preview_art.py` | offline matplotlib preview of the 2D art |

Rebuild: `python make.py`, `python -m fusionhelper.bundle <author>`,
`python -m fusionhelper.preflight <bundled>`, then in an EMPTY Fusion
document `python run_fusion.py <bundled>` and `python ctl.py paint`.

Outline and artwork coordinates are fixed constants in the part files;
the user parameters drive thicknesses, inlay depth, relief heights,
socket size/depth and the feet and legs.

Verdicts (2026-11-22): all three `warn` only for
`dimension.literal_expression` (layout positions are literals by
design); timeline, interference and liveness pass.

## Revision 2 (2026-11-22, same day)

- Jam biscuit and custard cream: bevelled rims (`edge_fillet`,
  `under_fillet`), embossed front patterns with a bevel (`relief_h`,
  `emboss_taper`), domed dimples on the jam biscuit, rounded corners on
  the custard cream.
- Rope sockets and loose legs replaced by print-in-place ball-jointed
  legs (`jointed_legs` in `common.py`): hip socket inside the biscuit,
  knee bowl on the thigh, teardrop balls, tip relief channels, one
  break-away tab per joint. Feet still push on (`foot_hole_d`).
- `probe_joints.py` measures retention (lift), swing clash (rotate) and
  overhangs; `spike_*_part.py` are the probes behind the fillet and
  taper limits; `ctl.py` gained `docs`.

Revision 3 (same day): all three biscuits rebuilt on one leg design
(knee bowl r 6.7, hip recess r 4.1) and verified: timeline,
interference and liveness pass; `probe_joints.py` reads 0.0 mm3 clash
at 30/60/90 deg swing and 2.6 mm3 lip engagement at 1 mm lift on each.
Rosy cheeks (jam biscuit, wafer) are spherical caps 0.9 mm proud
(`domed_cheeks`). Print orientation: on the back, legs straight up.
Not yet print-tested.

## Revision 4 (2026-11-22)

- Eyes and smile sit `face_sink` (1.2 mm) below the face; the colour is
  the bottom `inlay_d` of the pocket.
- Foot biscuits have bevelled rims (`foot_fillet`, bed edge at 0.4x).
- Pink wafer is four pink sheets (`wafer_1..4`) with three white cream
  layers (`wafer_cream_1..3`) set back `groove_d`; its legs are painted
  white by `ctl.py paint`.
- Post-build steps per document: `ctl.py paint`, then `ctl.py group`
  (cookie component + Feet component).
- `ctl.py activate jam|wafer|custard` finds a document by its bodies;
  `ctl.py undoall` rolls the active document back to empty for a
  rebuild. Do not switch Fusion tabs during a build: verify reads the
  active document.

## Revision 5 (2026-11-22)

Custard cream relief softened: swirl and tendril outlines are closed
splines (`CC_SMOOTH`), and each embossed set has its ridge tops rounded
by `CC_TOP_ROUND` (0.25 mm) via `soften_new_tops`. `spike_soften_part.py`
is the measurement behind it (polyline swirls take 0.12 mm at most,
spline swirls 0.3 mm). Jam biscuit and wafer geometry unchanged.

Revision 6: the jam biscuit gets the same treatment - rim ring and
splat arms (now spline outlines) have their tops rounded by
`JM_TOP_ROUND` (0.25 mm).

## Revision 7 (2026-11-22): print brace

First print: a leg wobbled (60 mm tower on a ball joint, one tab).
Every biscuit now carries a `print_brace` body in the cookie component:
a 1.2 mm wall on the bed just past the bottom edge, two buttresses
behind it, and five 45 degree struts per leg that end tangent to the
thigh and shin rods (`print_brace` in `common.py`). `probe_brace.py`
measures 0.0 mm strut-to-leg gap on all four leg parts and no overhang
faces. It snaps off after printing. Feet moved further out to clear the
buttresses. Not yet print-tested.

## Revision 8 (2026-11-22): single-joint legs at mid thickness

First print came off with hips near the front face (over-balanced) and
legs too long; the hip-to-knee part alone stood and sat well. Now:

- hip ball at MID thickness (`zc = face_z / 2`), reached through a well
  from the face; slot neck-wide round the ball, shaft-wide above the lip
  and beyond the socket wall;
- one segment per leg, `J_LEG` = 27 mm hip centre to end (no knee, no
  shin); printed height about 35 mm instead of 61;
- brace kept, three struts per leg.

`probe_joints.py` (leg_1): 0.0 mm3 clash at 15/30/45/60/75/90 deg,
2.6 mm3 lip engagement at 1 mm lift, on all three biscuits.

## Revision 9 (2026-11-22): brace bed pad

Printed brace was too thin and kept being dislodged. Wall and buttresses
are now 2.0 mm (`BR_T`) and the brace stands on a 0.8 mm flat pad with a
3 mm margin round its footprint (`BR_PAD`). `pipeline.sh <kind>` rebuilds
one biscuit end to end in its open document.

## Foot socket fit test (2026-11-22)

6.5 and 6.4 mm sockets both printed loose on the 6.2 mm leg end.
`feet_test_part.py` builds two pairs of feet in their own document:
`foot_hole_63` (6.3 mm, three sole dimples) and `foot_hole_62` (6.2 mm,
two sole dimples). `feet()` now takes `hole_param`, `tag` and `marks`.
Once a size is chosen: `python ctl.py setparam foot_hole_d "<size>"`
applies it to every open biscuit document.

Result: **6.3 mm is the push fit** (print-confirmed); `foot_hole_d` is 6.3 in the scripts and the three open biscuit documents.

## Chocolate sandwich cookie (2026-11-23)

Fourth character, `choc_part.py`: same size, face layout, hips, legs,
brace and feet as the jam biscuit. Dark `choc_base` / `choc_top` with a
white `filling`; embossed ring of 60 rim ticks, a ring line, seven
four-petal flowers and a plain oval where the jam biscuit has its
heart; eyes and smile are painted white (`ctl.py paint` detects the
`choc_` bodies). No brand name or emblem. `pipeline.sh choc` rebuilds
it; `ctl.py activate choc` finds its document.

## Revision 10 (2026-11-30): leg welds and banded brace

Print result: the ball let go of the socket floor. The printed 3MF
showed the leg tip at z 2.84 and the socket floor at 2.62 - a 0.22 mm
gap, one empty layer at 0.2 mm - so the leg's first layer was printed on
air, with nothing else holding it for 8 mm.

- `weld_pedestal`: a column under a 0.9 mm tip flat, zero gap.
- `weld_ribs`: two ribs on the hinge-axis sides of the socket touching
  the ball cone. Not on the wafer (they would root in a 1 mm cream
  layer that moves under a thickness edit).
- Scaffold struts are sunk 0.3 mm into the legs (`BR_BITE`), declared in
  `INTERFERENCE_ALLOWED`.
- `split_brace`: the scaffold is cut at the cookie's own layer planes
  into `print_brace_base`, `print_brace_fill` and `print_brace`, so the
  middle band can print in the filling's filament (jam, custard, choc).
- `probe_welds.py` confirms solid under the tip, ribs present at +-X and
  absent at +Y, and the strut bite volume.
- `fix_stdout.py` repairs Fusion's leaked output-stream wrappers;
  `pipeline.sh` runs it first.

Measured on all four: 0.0 mm3 swing clash from 30 to 90 deg and about
0.02 mm3 at 15 deg (the tip flat grazing its pedestal edge); lip
engagement 2.6 mm3 at 1 mm lift. None of this is print-proven yet.

## Revision 11 (2026-11-30): loose joint, scaffold holds the leg low down

Print result: revision 10 over-corrected. The legs were welded in so
firmly that moving them snapped the leg, not the welds. Owner decision:
the joint stays loose and the scaffold does the holding, attached much
lower.

- Joint: no ribs, no tab; ball gap 0.4 mm (`J_GAP`); neck 4.6 mm
  (`J_NECK_R`) in a 5.4 mm slot.
- Under the ball: a 0.8 mm support pin (`J_PIN_R`) below a 0.6 mm tip
  flat, zero gap - there only so the first layer lands on plastic.
- Scaffold: five struts per leg with necked tips (`BR_TIP`) sunk 0.15 mm
  (`BR_BITE`). The two lowest come in through the slot in the bottom
  edge and hold the ball at its centre height and the neck 5 mm above.
- `split_brace` keeps the strut pieces a band plane cuts off, names them
  `<band>_sN`, and rebuilds `INTERFERENCE_ALLOWED` from the real names.
- Wafer has the same joint as the others again (no ribs anywhere).

Measured on all four: 0.0 mm3 swing clash from 15 to 90 deg; lip
engagement 1.1 mm3 at 1 mm lift; pin under the tip centre and air
0.55 mm out; strut bites at the ball, neck and three shaft heights.
Not print-proven.

## Revision 12 (2026-12-02): wider pin, scaffold off

Prints: with the 0.8 mm pin one jam-biscuit leg shifted, and a custard
cream ball came off mid-print. With the 1.2 mm pin (`J_PIN_R` 0.6) the
jam biscuit printed fine. The owner now prints with slicer tree
supports through the leg slot, which held better than the scaffold, so
`SCAFFOLD = False` in `common.py` switches off `print_brace`,
`split_brace` and the slot-floor groove. The low-strut and groove code
(revision 11b: contact 2.6 mm below the ball centre, 1.6 mm groove)
stays behind that flag.

State in Fusion at the time of writing: only the jam biscuit was
rebuilt on the 1.2 mm pin (with scaffold and groove); the wafer, custard
cream and chocolate cookie are still on the 0.8 mm pin until rebuilt.

Update 2026-12-02: after a Fusion restart all four were rebuilt on the
1.2 mm pin with the scaffold off (jam 14 bodies, wafer 18, custard 12,
chocolate 12); timeline, interference and liveness pass and the joint
probes are unchanged. New documents came up as "Part" designs, which
refuse a second component, so `ctl.py group` now switches the design
intent to Hybrid first.

## Revision 13 (2026-12-03): neck collar

Print: the +X leg failed again on the custard cream (and it had been
the +X leg on the jam biscuit too). The ball printed and stayed; the
mess began at the neck. `probe_legs.py` shows both legs and sockets are
identical in the model, so the bias is in the print, not the CAD.

The neck stood in an 8.2 mm well, free to tip about 13 degrees on its
pin. The socket now closes above the ball into a snug collar round the
neck (`J_COLLAR_R` = neck + 0.3 mm, up to `J_COLLAR_TOP` 6.5 mm above the
ball centre), reached by a 45 degree cone. It covers +Y and both X
sides; -Y stays open as the swing slot. All four rebuilt and verified:
0.0 mm3 swing clash from 15 to 90 deg, lip engagement 3.8 mm3 at 1 mm
lift. Not print-proven.

## Christmas tree (2026-12-03)

Fifth character, `tree_part.py`: a three-tier green tree, 46 mm wide and
about 71 mm tall to the star tip, 16 mm thick, on the same legs (hip
ball at mid thickness, neck collar, 1.2 mm pin) and push-on feet.
Bodies: `tree`, `star` (full thickness plus `star_h`, seated over the
apex), `tinsel_1..3` (red swags, `tinsel_h` high, tops rounded),
`light_1..8` and `bauble_red_1..3` / `bauble_silver_1..3` (spherical
caps via `domes`), `ink_*` face, legs, feet. Brown legs and boots with
white tops are set by `ctl.py paint`.

`check_tree.py` checks every decoration offline against the outline,
the tinsel, each other and the hip wells, and draws `tree_preview.png`.
`spike_tree_part.py` is the measurement behind the outline's spline
sampling and the fixed 1 mm face bevel. `pipeline.sh tree` rebuilds it.
Verified: timeline, interference, liveness pass; legs identical; 0.0
mm3 swing clash from 15 to 90 deg. Not printed.

Tree feet (2026-12-03): the tree stands on two presents instead of the
biscuit feet (`present_feet` in `common.py`): 18 mm square boxes,
`present_h` (12 mm) tall, with a ribbon cross inlaid 0.8 mm over the top
and down all four sides and a two-loop bow beside the 6.3 mm leg
socket. Bodies `foot_box_N`, `foot_ribbon_N_*`, `foot_bow_N_*`; the
socket splits each top cross into four arms, which Fusion names
`foot_ribbon_N_top`, `... (1)`, `(2)`, `(3)`. `ctl.py paint` makes both
boxes red, present 1 (+X) silver-ribboned and present 2 (-X)
green-ribboned. `common_params(ctx, cookie_feet=False)` leaves out the
biscuit-foot parameters.

Wafer (2026-12-05): cream layers set back 0.3 mm instead of 0.8 mm (`groove_d`); 0.8 overhung too far to print without supports. Applied to the open document as a parameter edit.
Wafer cream layers are now 1.6 mm thick (`groove_h`), chosen so every colour boundary falls on a 0.2 mm layer.

Wafer feet (2026-12-06): the wafer's foot socket is 6.25 mm
(`common_params(ctx, foot_hole="6.25 mm")`); the other characters stay
at the print-proven 6.3 mm. `ctl.py setparam <name> <expr> [prefix]` can
now target one character by body-name prefix. The biscuit documents had
been closed, so the wafer was rebuilt in a new document.

Working copy: this branch lives in the worktree
`C:/Users/gethi/sources/FusionHelper-biscuits`; the main checkout is
shared with other sessions and may be on another branch.
