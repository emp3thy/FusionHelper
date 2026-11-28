import math

import adsk.core
import adsk.fusion

from fusionhelper.buildkit import BuildCtx

FH_ATTEMPT = 1
FH_OPTS = {"liveness_budget_s": 240, "max_bodies": 80}
INTERFERENCE_ALLOWED = []

MM = 0.1  # layout constants are written in mm; the API is cm

# @@DATA@@

# ---- stack expressions: one value, stated once -------------------------
Z_L1 = "plate_t + rail_h"                          # layer-1 gear underside
Z_L1_TOP = "plate_t + rail_h + gear_t"
Z_P1 = "plate_t + rail_h + gear_t + float_g"       # layer-1 post tops
Z_L2 = "plate_t + rail_h + gear_t + layer_gap"     # layer-2 gear underside
Z_P2 = "plate_t + rail_h + gear_t + layer_gap + gear2_t + float_g"
H_POST1 = "rail_h + gear_t + float_g"
H_POST2 = "rail_h + gear_t + layer_gap + gear2_t + float_g"
H_SHOULDER = "rail_h + gear_t + layer_gap"
H_UPPER = "layer_gap + gear2_t"                    # hub / pinion above L1
H_COMPOUND = "gear_t + layer_gap + gear2_t"

PARAMS = (
    ("plate_t", "3 mm", "face plate thickness"),
    ("rail_h", "1 mm", "thrust bosses and ring rail above the plate"),
    ("gear_t", "6 mm", "layer-1 gear thickness"),
    ("gear2_t", "5 mm", "layer-2 gear thickness"),
    ("layer_gap", "6 mm", "air between layer 1 and layer 2"),
    ("float_g", "0.4 mm", "axial float under every cap and the bridge"),
    ("rim_h", "23 mm", "front rim height above the plate"),
    ("bridge_t", "3 mm", "planet bridge thickness"),
    ("cap_t", "2 mm", "hub cap thickness"),
    ("cbore_d", "1.7 mm", "counterbore for the can screws"),
    ("can_d", "40 mm", "rear motor can depth (plate stand-off)"),
    ("can_floor_t", "2 mm", "motor can floor"),
    ("cradle_seat", "22.5 mm", "cradle base below the plate back"),
    ("cradle_len", "20 mm", "motor cradle length"),
    ("shaft_grip", "7 mm", "D-bore depth in motor B's drive shaft"),
)
H_TUBE = "rail_h + gear_t + layer_gap - float_g"   # motor B bushing tube
H_GEAR_C = "gear_t + layer_gap - float_g"          # gear C with its spacer


# ---- Fusion helpers (fixed-art pattern from artifacts/biscuits) --------

def fixed_sketch(ctx, plane, name, z_cm, polys=(), circles=(), want=-1):
    """Fixed-art sketch: closed polylines and circles at mm coordinates,
    mapped through the sketch's own transform (R6), then fixed. `want`
    is the expected profile count (default: one per shape; None skips
    the check for nested or overlapping shapes)."""
    sk = ctx.root.sketches.add(plane)
    sk.name = name
    sk.isComputeDeferred = True
    lines = sk.sketchCurves.sketchLines
    for poly in polys:
        adsk.doEvents()
        pts = [sk.modelToSketchSpace(ctx.pt(x * MM, y * MM, z_cm))
               for x, y in poly]
        first = lines.addByTwoPoints(pts[0], pts[1])
        prev = first
        for k in range(2, len(pts)):
            if k % 20 == 0:
                adsk.doEvents()
            prev = lines.addByTwoPoints(prev.endSketchPoint, pts[k])
        lines.addByTwoPoints(prev.endSketchPoint, first.startSketchPoint)
    for (x, y, r) in circles:
        adsk.doEvents()
        sk.sketchCurves.sketchCircles.addByCenterRadius(
            sk.modelToSketchSpace(ctx.pt(x * MM, y * MM, z_cm)), r * MM)
    for c in sk.sketchCurves:
        adsk.doEvents()
        if not c.isFixed:
            c.isFixed = True
    for sp in sk.sketchPoints:
        adsk.doEvents()
        if sp.isFullyConstrained or sp.isFixed:
            continue
        sp.isFixed = True
    sk.isComputeDeferred = False
    if want == -1:
        want = len(polys) + len(circles)
    if want is not None and sk.profiles.count != want:
        raise RuntimeError("%s: %d profiles, expected %d"
                           % (name, sk.profiles.count, want))
    return sk


def ring_profile(sk):
    ring = adsk.core.ObjectCollection.create()
    for pr in sk.profiles:  # fusionhelper: allow R11 — collection add, not a document mutation
        if pr.profileLoops.count == 2:
            ring.add(pr)
    if ring.count != 1:
        raise RuntimeError("%s: %d ring profiles" % (sk.name, ring.count))
    return ring


def prof_area(profs):
    total = 0.0
    for i in range(profs.count):
        total += profs.item(i).areaProperties().area
    return total


def depth_cm(ctx, expr):
    return ctx.des.unitsManager.evaluateExpression(expr, "cm")


def extrude(ctx, profs, op, dist_expr, name, participants=None):
    inp = ctx.extrudes.createInput(profs, op)
    ext = adsk.fusion.DistanceExtentDefinition.create(ctx.cbs(dist_expr))
    inp.setOneSideExtent(ext, ctx.dirs.PositiveExtentDirection)
    if participants is not None:
        inp.participantBodies = participants
    f = ctx.extrudes.add(inp)
    f.name = name
    return f


def new_bodies(ctx, profs, dist_expr, name):
    f = extrude(ctx, profs, ctx.ops.NewBodyFeatureOperation, dist_expr,
                name + "_extrude")
    bodies = [f.bodies.item(i) for i in range(f.bodies.count)]
    if not bodies:
        raise RuntimeError("%s made no body" % name)
    if len(bodies) == 1:
        bodies[0].name = name
    else:
        for i, b in enumerate(bodies):
            b.name = "%s_%d" % (name, i + 1)
    return bodies


def cut_up(ctx, profs, dist_expr, targets, name, min_frac=0.5):
    """Cut upward (+normal) from the sketch plane; volume-validated
    against profile area x depth. min_frac < 0.5 is for cuts whose
    profile deliberately overhangs the body (tooth spaces, notches)."""
    want = prof_area(profs) * depth_cm(ctx, dist_expr)
    v0 = sum(b.volume for b in targets)
    f = extrude(ctx, profs, ctx.ops.CutFeatureOperation, dist_expr,
                name + "_cut", participants=targets)
    dv = v0 - sum(b.volume for b in targets)
    if dv < min_frac * want:
        raise RuntimeError("%s cut removed %.5f of %.5f cm3"
                           % (name, dv, want))
    return f


def join_up(ctx, profs, dist_expr, target, name, min_frac=0.4):
    want = prof_area(profs) * depth_cm(ctx, dist_expr)
    v0 = target.volume
    extrude(ctx, profs, ctx.ops.JoinFeatureOperation, dist_expr,
            name + "_join", participants=[target])
    dv = target.volume - v0
    if dv < min_frac * want:
        raise RuntimeError("%s join added %.5f of %.5f cm3"
                           % (name, dv, want))


def rot_pts(pts, ang):
    c, s = math.cos(ang), math.sin(ang)
    return [(x * c - y * s, x * s + y * c) for x, y in pts]


def rect(x0, y0, x1, y1, ang_deg=0.0):
    return rot_pts([(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
                   math.radians(ang_deg))


def square(half):
    return rect(-half, -half, half, half)


def run(_context: str):
    app = adsk.core.Application.get()
    ctx = BuildCtx(app)
    root = ctx.root
    cbs = ctx.cbs
    cpats = root.features.circularPatternFeatures
    popts = adsk.fusion.PatternComputeOptions
    healthy = (adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState,
               adsk.fusion.FeatureHealthStates.WarningFeatureHealthState)

    # A timed-out client may retry the request: a second run must stop
    # here, loudly, rather than build a second copy on top of the first.
    if root.bRepBodies.count or root.sketches.count:
        raise RuntimeError("gear-art builds in an EMPTY document: found "
                           "%d bodies, %d sketches"
                           % (root.bRepBodies.count, root.sketches.count))

    for nm, val, note in PARAMS:
        adsk.doEvents()
        ctx.up.add(nm, cbs(val), "mm", note)

    def zc(expr):
        return depth_cm(ctx, expr)

    xy = root.xYConstructionPlane
    pl_plate = ctx.plane_at_z("plate_t", "plate_top_plane")
    pl_l1 = ctx.plane_at_z(Z_L1, "layer1_plane")
    pl_l1_top = ctx.plane_at_z(Z_L1_TOP, "layer1_top_plane")
    pl_p1 = ctx.plane_at_z(Z_P1, "post1_top_plane")
    pl_l2 = ctx.plane_at_z(Z_L2, "layer2_plane")
    pl_p2 = ctx.plane_at_z(Z_P2, "post2_top_plane")
    z_plate, z_l1, z_l1_top = zc("plate_t"), zc(Z_L1), zc(Z_L1_TOP)
    z_p1, z_l2, z_p2 = zc(Z_P1), zc(Z_L2), zc(Z_P2)

    def move_xy(bodies, c, name, z_expr="0 mm"):
        mv = adsk.core.ObjectCollection.create()
        for b in bodies:  # fusionhelper: allow R11 — collection add, not a document mutation
            mv.add(b)
        mi = root.features.moveFeatures.createInput2(mv)
        mi.defineAsTranslateXYZ(cbs("%.4f mm" % c[0]), cbs("%.4f mm" % c[1]),
                                cbs(z_expr), True)
        root.features.moveFeatures.add(mi).name = name + "_to_station"

    def cut_teeth(body, space_pts, n, name, plane, z_cm, t_expr):
        """ONE tooth space cut, then a circular pattern (orrery recipe).
        Built at the origin so the pattern axis is the root Z axis."""
        sk = fixed_sketch(ctx, plane, name + "_space", z_cm,
                          polys=[space_pts])
        v0 = body.volume
        fc = cut_up(ctx, ctx.all_profiles(sk), t_expr, [body], name,
                    min_frac=0.25)
        one = v0 - body.volume
        coll = adsk.core.ObjectCollection.create()
        coll.add(fc)
        pin = cpats.createInput(coll, root.zConstructionAxis)
        pin.quantity = cbs(str(n))
        pin.totalAngle = cbs("360 deg")
        pin.isSymmetric = False
        pin.patternComputeOption = popts.AdjustPatternCompute  # pyright: ignore[reportAttributeAccessIssue]
        pf = cpats.add(pin)
        pf.name = name + "_pattern"
        got = v0 - body.volume
        if pf.healthState not in healthy or got < 0.9 * n * one:
            raise RuntimeError("%s pattern removed %.4f of %.4f cm3"
                               % (name, got, n * one))

    def blank(name, r_mm, plane, z_cm, t_expr):
        sk = fixed_sketch(ctx, plane, name + "_blank", z_cm,
                          circles=[(0, 0, r_mm)])
        return new_bodies(ctx, ctx.all_profiles(sk), t_expr, name)[0]

    def pierce(body, name, plane, z_cm, t_expr, polys=(), circles=()):
        """Windows, lightening holes and bores: disjoint shapes, one cut."""
        if not polys and not circles:
            return
        sk = fixed_sketch(ctx, plane, name + "_pierce", z_cm,
                          polys=polys, circles=circles)
        cut_up(ctx, ctx.all_profiles(sk), t_expr, [body], name + "_pierce")

    def spur(name, plane, z_cm, t_expr, bore=True):
        """A posted spur gear at the origin: blank, teeth, windows."""
        g = GEARS[name]
        body = blank(name, g["tip"], plane, z_cm, t_expr)
        cut_teeth(body, g["space"], g["N"], name + "_tooth", plane, z_cm,
                  t_expr)
        circles = list(g["holes"])
        if bore:
            circles.append((0, 0, BORE_R))
        pierce(body, name, plane, z_cm, t_expr, polys=g["windows"],
               circles=circles)
        return body

    # ---- rear motor can + cradle (built floor-down, then dropped) ------
    sk = fixed_sketch(ctx, xy, "can_floor", 0, circles=[(0, 0, 45.0)])
    can = new_bodies(ctx, ctx.all_profiles(sk), "can_floor_t",
                     "motor_can")[0]
    sk = fixed_sketch(ctx, xy, "can_wall", 0,
                      circles=[(0, 0, 43.0), (0, 0, 45.0)], want=2)
    join_up(ctx, ring_profile(sk), "can_d", can, "can_wall")
    sk = fixed_sketch(ctx, xy, "can_pillars", 0,
                      circles=[(x, y, 4.5) for x, y in CAN_SCREWS])
    join_up(ctx, ctx.all_profiles(sk), "can_d", can, "can_pillars")
    sk = fixed_sketch(ctx, xy, "can_socket", 0, polys=[square(12.5)])
    join_up(ctx, ctx.all_profiles(sk), "can_d - 1 mm", can, "can_socket")
    pl_cf = ctx.plane_at_z("can_floor_t", "can_floor_plane")
    sk = fixed_sketch(ctx, pl_cf, "can_motor_well", zc("can_floor_t"),
                      polys=[square(7.0)])
    cut_up(ctx, ctx.all_profiles(sk), "can_d", [can], "can_motor_well")
    pl_seat = ctx.plane_at_z("can_d - cradle_seat", "cradle_seat_plane")
    z_seat = zc("can_d - cradle_seat")
    sk = fixed_sketch(ctx, pl_seat, "can_cradle_pocket", z_seat,
                      polys=[square(10.2)])
    cut_up(ctx, ctx.all_profiles(sk), "cradle_seat", [can],
           "can_cradle_pocket", min_frac=0.3)
    sk = fixed_sketch(ctx, pl_cf, "can_wire_slot", zc("can_floor_t"),
                      polys=[rect(-3.0, -14.0, 3.0, -6.0)])
    cut_up(ctx, ctx.all_profiles(sk), "10 mm", [can], "can_wire_slot")
    pl_cp = ctx.plane_at_z("can_d - 10 mm", "can_pilot_plane")
    sk = fixed_sketch(ctx, pl_cp, "can_pilots", zc("can_d - 10 mm"),
                      circles=[(x, y, PILOT_R) for x, y in CAN_SCREWS])
    cut_up(ctx, ctx.all_profiles(sk), "10 mm", [can], "can_pilots")
    # keyhole: Ø9 entry below a 4.6 mm slot, so the piece drops onto a
    # wall screw. Overlapping shapes -> three profiles, all cut.
    sk = fixed_sketch(ctx, xy, "can_keyhole", 0,
                      polys=[rect(-2.3, 24.0, 2.3, 33.0)],
                      circles=[(0, 24.0, 4.5)], want=None)
    cut_up(ctx, ctx.all_profiles(sk), "can_floor_t", [can], "can_keyhole")
    pl_cn = ctx.plane_at_z("can_d - 7 mm", "can_notch_plane")
    sk = fixed_sketch(ctx, pl_cn, "can_cable_notch", zc("can_d - 7 mm"),
                      polys=[rect(42.0, -4.0, 46.0, 4.0, ang_deg=245.0)])
    cut_up(ctx, ctx.all_profiles(sk), "7 mm", [can], "can_cable_notch",
           min_frac=0.3)
    sk = fixed_sketch(ctx, pl_seat, "cradle_block", z_seat,
                      polys=[square(9.8)])
    cradle = new_bodies(ctx, ctx.all_profiles(sk), "cradle_len",
                        "motor_cradle")[0]
    # N20 body is 12 x 10 mm; verify against the motor in hand
    sk = fixed_sketch(ctx, pl_seat, "cradle_pocket", z_seat,
                      polys=[rect(-6.1, -5.1, 6.1, 5.1)])
    cut_up(ctx, ctx.all_profiles(sk), "cradle_len", [cradle],
           "cradle_pocket")
    move_xy([can, cradle], (0.0, 0.0), "motor_can", z_expr="0 mm - can_d")
    print("FH can %.2f cm3, cradle %.2f cm3" % (can.volume, cradle.volume))

    # ---- motor B pod + cradle: the same motor seat, behind nautilus 2 ---
    # Drawn turned by pod_deg so its two screws sit tangentially and its
    # cable notch faces the rim, away from the centre can.
    pa = DRIVE_B["pod_deg"]
    pr = DRIVE_B["pod_r"]
    pod_pil = rot_pts([(DRIVE_B["screw_off"], 0.0),
                       (-DRIVE_B["screw_off"], 0.0)], math.radians(pa))
    sk = fixed_sketch(ctx, xy, "pod_floor", 0, circles=[(0, 0, pr)])
    pod = new_bodies(ctx, ctx.all_profiles(sk), "can_floor_t",
                     "motor_pod")[0]
    sk = fixed_sketch(ctx, xy, "pod_wall", 0,
                      circles=[(0, 0, pr - 2.0), (0, 0, pr)], want=2)
    join_up(ctx, ring_profile(sk), "can_d", pod, "pod_wall")
    sk = fixed_sketch(ctx, xy, "pod_pillars", 0,
                      circles=[(x, y, 4.5) for x, y in pod_pil])
    join_up(ctx, ctx.all_profiles(sk), "can_d", pod, "pod_pillars")
    sk = fixed_sketch(ctx, xy, "pod_socket", 0,
                      polys=[rect(-12.5, -12.5, 12.5, 12.5, pa)])
    join_up(ctx, ctx.all_profiles(sk), "can_d - 1 mm", pod, "pod_socket")
    sk = fixed_sketch(ctx, pl_cf, "pod_motor_well", zc("can_floor_t"),
                      polys=[rect(-7.0, -7.0, 7.0, 7.0, pa)])
    cut_up(ctx, ctx.all_profiles(sk), "can_d", [pod], "pod_motor_well")
    sk = fixed_sketch(ctx, pl_seat, "pod_cradle_pocket", z_seat,
                      polys=[rect(-10.2, -10.2, 10.2, 10.2, pa)])
    cut_up(ctx, ctx.all_profiles(sk), "cradle_seat", [pod],
           "pod_cradle_pocket", min_frac=0.3)
    sk = fixed_sketch(ctx, pl_cf, "pod_wire_slot", zc("can_floor_t"),
                      polys=[rect(-3.0, -14.0, 3.0, -6.0, pa)])
    cut_up(ctx, ctx.all_profiles(sk), "10 mm", [pod], "pod_wire_slot")
    sk = fixed_sketch(ctx, pl_cp, "pod_pilots", zc("can_d - 10 mm"),
                      circles=[(x, y, PILOT_R) for x, y in pod_pil])
    cut_up(ctx, ctx.all_profiles(sk), "10 mm", [pod], "pod_pilots")
    sk = fixed_sketch(ctx, pl_cn, "pod_cable_notch", zc("can_d - 7 mm"),
                      polys=[rect(pr - 3.0, -4.0, pr + 1.0, 4.0,
                                  ang_deg=pa - 90.0)])
    cut_up(ctx, ctx.all_profiles(sk), "7 mm", [pod], "pod_cable_notch",
           min_frac=0.3)
    sk = fixed_sketch(ctx, pl_seat, "pod_cradle_block", z_seat,
                      polys=[rect(-9.8, -9.8, 9.8, 9.8, pa)])
    pod_cradle = new_bodies(ctx, ctx.all_profiles(sk), "cradle_len",
                            "pod_cradle")[0]
    sk = fixed_sketch(ctx, pl_seat, "pod_cradle_slot", z_seat,
                      polys=[rect(-6.1, -5.1, 6.1, 5.1, pa)])
    cut_up(ctx, ctx.all_profiles(sk), "cradle_len", [pod_cradle],
           "pod_cradle_slot")
    move_xy([pod, pod_cradle], DRIVE_B["c"], "motor_pod",
            z_expr="0 mm - can_d")
    print("FH pod %.2f cm3, cradle %.2f cm3" % (pod.volume,
                                                pod_cradle.volume))

    # ---- face plate: disc, rim, bosses, posts, rail ---------------------
    sk = fixed_sketch(ctx, xy, "plate_disc", 0, circles=[(0, 0, PLATE_R)])
    plate = new_bodies(ctx, ctx.all_profiles(sk), "plate_t",
                       "face_plate")[0]
    sk = fixed_sketch(ctx, pl_plate, "plate_rim", z_plate,
                      circles=[(0, 0, RIM_IN_R), (0, 0, PLATE_R)], want=2)
    join_up(ctx, ring_profile(sk), "rim_h", plate, "plate_rim")
    posts1 = PLANET_POSTS + POSTS_L1
    sk = fixed_sketch(
        ctx, pl_plate, "plate_bosses", z_plate,
        circles=[(x, y, BOSS_R) for x, y in posts1 + POSTS_L2]
        + [(0, 0, 8.0)])
    join_up(ctx, ctx.all_profiles(sk), "rail_h", plate, "plate_bosses")
    sk = fixed_sketch(ctx, pl_plate, "plate_ring_rail", z_plate,
                      circles=[(0, 0, RING_RAIL[0]), (0, 0, RING_RAIL[1])],
                      want=2)
    join_up(ctx, ring_profile(sk), "rail_h", plate, "plate_ring_rail")
    sk = fixed_sketch(ctx, pl_plate, "plate_posts1", z_plate,
                      circles=[(x, y, POST_R) for x, y in posts1])
    join_up(ctx, ctx.all_profiles(sk), H_POST1, plate, "plate_posts1")
    sk = fixed_sketch(ctx, pl_plate, "plate_posts2", z_plate,
                      circles=[(x, y, POST_R) for x, y in POSTS_L2])
    join_up(ctx, ctx.all_profiles(sk), H_POST2, plate, "plate_posts2")
    sk = fixed_sketch(ctx, pl_plate, "plate_shoulders", z_plate,
                      circles=[(x, y, SHOULDER_R) for x, y in POSTS_TALL])
    join_up(ctx, ctx.all_profiles(sk), H_SHOULDER, plate, "plate_shoulders")
    sk = fixed_sketch(ctx, pl_l2, "plate_journals", z_l2,
                      circles=[(x, y, POST_R) for x, y in POSTS_TALL])
    join_up(ctx, ctx.all_profiles(sk), "gear2_t + float_g", plate,
            "plate_journals")
    # motor B's shaft runs in a bushing tube that stands between the
    # layer-1 gears, where the second nautilus post used to be
    bx, by = DRIVE_B["c"]
    sk = fixed_sketch(ctx, pl_plate, "plate_drive_tube", z_plate,
                      circles=[(bx, by, DRIVE_B["bore_r"]),
                               (bx, by, DRIVE_B["tube_r"])], want=2)
    join_up(ctx, ring_profile(sk), H_TUBE, plate, "plate_drive_tube")
    every_post = posts1 + POSTS_L2 + POSTS_TALL
    sk = fixed_sketch(ctx, xy, "plate_pilots", 0,
                      circles=[(x, y, PILOT_R) for x, y in every_post])
    cut_up(ctx, ctx.all_profiles(sk), "plate_t + " + H_POST2 + " + 1 mm",
           [plate], "plate_pilots", min_frac=0.3)
    sk = fixed_sketch(ctx, xy, "plate_shaft_holes", 0,
                      circles=[(0, 0, 2.5), (bx, by, 2.5)])
    cut_up(ctx, ctx.all_profiles(sk), Z_L1, [plate], "plate_shaft_holes")
    back_screws = CAN_SCREWS + DRIVE_B["screws"]
    sk = fixed_sketch(ctx, xy, "plate_can_holes", 0,
                      circles=[(x, y, SCREW_R) for x, y in back_screws])
    cut_up(ctx, ctx.all_profiles(sk), "plate_t", [plate], "plate_can_holes")
    pl_cb = ctx.plane_at_z("plate_t - cbore_d", "cbore_plane")
    sk = fixed_sketch(ctx, pl_cb, "plate_cbores", zc("plate_t - cbore_d"),
                      circles=[(x, y, CBORE_R) for x, y in back_screws])
    cut_up(ctx, ctx.all_profiles(sk), "cbore_d", [plate], "plate_cbores",
           min_frac=0.4)
    print("FH plate %.2f cm3, %d posts" % (plate.volume, len(every_post)))

    # ---- planetary core --------------------------------------------------
    g = GEARS["sun"]
    sun = blank("sun", g["tip"], pl_l1, z_l1, "gear_t")
    cut_teeth(sun, g["space"], g["N"], "sun_tooth", pl_l1, z_l1, "gear_t")
    pierce(sun, "sun", pl_l1, z_l1, "gear_t", polys=[KEY_HOLE])
    sk = fixed_sketch(ctx, pl_l1, "drive_key_hex", z_l1, polys=[KEY_HEX])
    key = new_bodies(ctx, ctx.all_profiles(sk), "gear_t", "drive_key")[0]
    pierce(key, "drive_key", pl_l1, z_l1, "gear_t", polys=[KEY_BORE])

    g = GEARS["ring"]
    sk = fixed_sketch(ctx, pl_l1, "ring_blank", z_l1,
                      circles=[(0, 0, g["tip_int"]), (0, 0, g["tip"])],
                      want=2)
    ring = new_bodies(ctx, ring_profile(sk), "gear_t", "ring")[0]
    cut_teeth(ring, g["space"], g["N"], "ring_ext", pl_l1, z_l1, "gear_t")
    cut_teeth(ring, g["space_int"], g["N_int"], "ring_int", pl_l1, z_l1,
              "gear_t")
    print("FH sun %.2f ring %.2f cm3" % (sun.volume, ring.volume))

    for i in range(len(PLANET_POSTS)):
        adsk.doEvents()
        nm = "planet_%d" % (i + 1)
        b = spur(nm, pl_l1, z_l1, "gear_t")
        move_xy([b], GEARS[nm]["c"], nm)

    # ---- satellites on the ring's outer teeth ---------------------------
    for nm in ("gear_a", "gear_h", "gear_b", "gear_b2", "gear_f", "gear_g"):
        adsk.doEvents()
        b = spur(nm, pl_l1, z_l1, "gear_t")
        move_xy([b], GEARS[nm]["c"], nm)
        print("FH %s %.2f cm3" % (nm, b.volume))

    # gear C carries a round spacer collar. Nautilus 1 idles on the same
    # post above it, float_g clear, and belongs to motor B's train.
    gc = spur("gear_c", pl_l1, z_l1, "gear_t", bore=False)
    sk = fixed_sketch(ctx, pl_l1_top, "gear_c_collar", z_l1_top,
                      circles=[(0, 0, COLLAR_R)])
    join_up(ctx, ctx.all_profiles(sk), "layer_gap - float_g", gc,
            "gear_c_collar")
    pierce(gc, "gear_c_bore", pl_l1, z_l1, H_GEAR_C,
           circles=[(0, 0, BORE_R)])
    move_xy([gc], GEARS["gear_c"]["c"], "gear_c")

    # gear D carries a tall 12T pinion, one printed part
    gd = spur("gear_d", pl_l1, z_l1, "gear_t", bore=False)
    gp = GEARS["pinion"]
    sk = fixed_sketch(ctx, pl_l1_top, "pinion_blank", z_l1_top,
                      circles=[(0, 0, gp["tip"])])
    join_up(ctx, ctx.all_profiles(sk), H_UPPER, gd, "pinion_blank")
    cut_teeth(gd, gp["space"], gp["N"], "pinion_tooth", pl_l1_top,
              z_l1_top, H_UPPER)
    pierce(gd, "gear_d_bore", pl_l1, z_l1, H_COMPOUND,
           circles=[(0, 0, BORE_R)])
    move_xy([gd], GEARS["gear_d"]["c"], "gear_d")
    print("FH gear_c %.2f gear_d %.2f cm3" % (gc.volume, gd.volume))

    # ---- layer 2: slow wheel and the nautilus pair ----------------------
    sw = spur("slow_wheel", pl_l2, z_l2, "gear2_t")
    move_xy([sw], GEARS["slow_wheel"]["c"], "slow_wheel")
    for nm, outline, rot, c, hub in (
            ("nautilus_1", NAUT1, NAUT["rot1"], NAUT["c1"], "bore"),
            ("nautilus_2", NAUT2, NAUT["rot2"], NAUT["c2"], "hex")):
        adsk.doEvents()
        sk = fixed_sketch(ctx, pl_l2, nm + "_outline", z_l2,
                          polys=[rot_pts(outline, rot)])
        nb = new_bodies(ctx, ctx.all_profiles(sk), "gear2_t", nm)[0]
        hl = [(x * math.cos(rot) - y * math.sin(rot),
               x * math.sin(rot) + y * math.cos(rot), r)
              for x, y, r in NAUT["holes"]]
        if hub == "hex":
            # world-aligned, to drop onto the drive shaft's hex as modelled
            pierce(nb, nm, pl_l2, z_l2, "gear2_t", polys=[HEX_HOLE],
                   circles=hl)
        else:
            pierce(nb, nm, pl_l2, z_l2, "gear2_t",
                   circles=hl + [(0, 0, BORE_R)])
        move_xy([nb], c, nm)
        print("FH %s %.2f cm3" % (nm, nb.volume))

    # ---- motor B drive shaft: journal in the tube, hex for nautilus 2 ----
    # Prints hex-down. D-bore at the motor end, screw pilot at the hex end;
    # like the drive key it is the part meant to strip in a jam.
    sk = fixed_sketch(ctx, pl_l1, "shaft_b_journal", z_l1,
                      circles=[(0, 0, DRIVE_B["shaft_r"])])
    shaft = new_bodies(ctx, ctx.all_profiles(sk), "gear_t + layer_gap",
                       "drive_shaft_b")[0]
    sk = fixed_sketch(ctx, pl_l2, "shaft_b_hex", z_l2, polys=[HEX_HUB])
    join_up(ctx, ctx.all_profiles(sk), "gear2_t + float_g", shaft,
            "shaft_b_hex")
    pierce(shaft, "shaft_b_grip", pl_l1, z_l1, "shaft_grip",
           polys=[KEY_BORE])
    pl_sp = ctx.plane_at_z(Z_P2 + " - 9 mm", "shaft_pilot_plane")
    sk = fixed_sketch(ctx, pl_sp, "shaft_b_pilot", zc(Z_P2 + " - 9 mm"),
                      circles=[(0, 0, PILOT_R)])
    cut_up(ctx, ctx.all_profiles(sk), "9 mm", [shaft], "shaft_b_pilot")
    move_xy([shaft], DRIVE_B["c"], "drive_shaft_b")
    print("FH drive shaft B %.2f cm3" % shaft.volume)

    # ---- retention: planet bridge and hub caps --------------------------
    sk = fixed_sketch(ctx, pl_p1, "bridge_outline", z_p1, polys=[BRIDGE])
    bridge = new_bodies(ctx, ctx.all_profiles(sk), "bridge_t",
                        "planet_bridge")[0]
    pierce(bridge, "bridge", pl_p1, z_p1, "bridge_t",
           circles=[(x, y, SCREW_R) for x, y in PLANET_POSTS])
    for nm, plane, z_cm, spots in (("cap_low", pl_p1, z_p1, CAPS_L1),
                                   ("cap_high", pl_p2, z_p2, CAPS_L2)):
        adsk.doEvents()
        sk = fixed_sketch(ctx, plane, nm + "_discs", z_cm,
                          circles=[(x, y, CAP_R) for x, y in spots])
        caps = new_bodies(ctx, ctx.all_profiles(sk), "cap_t", nm)
        sk = fixed_sketch(ctx, plane, nm + "_holes", z_cm,
                          circles=[(x, y, SCREW_R) for x, y in spots])
        cut_up(ctx, ctx.all_profiles(sk), "cap_t", caps, nm + "_holes")
        if len(caps) != len(spots):
            raise RuntimeError("%s: %d caps for %d posts"
                               % (nm, len(caps), len(spots)))

    # can, cradle, pod, pod cradle, plate, key, drive shaft, bridge +
    # every gear (the pinion is part of gear D) + the nautilus pair + caps
    want_bodies = 8 + (len(GEARS) - 1) + 2 + len(CAPS_L1) + len(CAPS_L2)
    if root.bRepBodies.count != want_bodies:
        raise RuntimeError("expected %d bodies, found %d"
                           % (want_bodies, root.bRepBodies.count))
    print("FH BUILD OK: %d bodies" % root.bRepBodies.count)
