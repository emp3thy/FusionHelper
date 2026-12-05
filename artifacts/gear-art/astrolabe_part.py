import math

import adsk.core
import adsk.fusion

from fusionhelper.buildkit import BuildCtx

FH_ATTEMPT = 1
FH_OPTS = {"liveness_budget_s": 600, "max_bodies": 80}
INTERFERENCE_ALLOWED = []

MM = 0.1  # layout constants are written in mm; the API is cm

# @@DATA@@

# ---- stack expressions: one value, stated once -------------------------
Z_L1 = "plate_t + rail_h"                          # layer-1 gear underside
Z_P1 = "plate_t + rail_h + gear_t + float_g"       # layer-1 post tops
Z_L2 = "plate_t + rail_h + gear_t + layer_gap"     # layer-2 gear underside
H_POST1 = "rail_h + gear_t + float_g"
H_POST2 = "rail_h + gear_t + layer_gap + gear2_t + float_g"
H_POST3 = ("rail_h + gear_t + layer_gap + gear2_t + layer2_gap + gear3_t"
           " + float_g")
H_SHOULDER = "rail_h + gear_t + layer_gap"         # centre post, thick part
H_JOURNAL = "gear2_t + layer2_gap + gear3_t + float_g"
Z_L1_TOP = "plate_t + rail_h + gear_t"
H_TALL = "layer_gap + gear2_t + layer2_gap + gear3_t"   # pinion up to layer 3

# motor B's back-layer gears: layout name -> body name
B_GEARS = (("b_i1", "idler_1"), ("b_i2", "idler_2"), ("b_i3", "idler_3"),
           ("b_i4", "idler_4"), ("b_j", "follower_b"))

# name, value, note, and the STACK key in the layout data it must equal
PARAMS = (
    ("plate_t", "3 mm", "face plate thickness", "PLATE_T"),
    ("rail_h", "1 mm", "thrust bosses and ring rail above the plate",
     "RAIL_H"),
    ("gear_t", "6 mm", "layer-1 gear and ring thickness", "GEAR_T"),
    ("layer_gap", "6 mm", "air between layer 1 and layer 2", "GAP1"),
    ("gear2_t", "5 mm", "layer-2 gear thickness", "GEAR2_T"),
    ("layer2_gap", "5 mm", "air between layer 2 and layer 3", "GAP2"),
    ("gear3_t", "4 mm", "layer-3 gear thickness", "GEAR3_T"),
    ("float_g", "0.4 mm", "axial float under every cap and keeper",
     "FLOAT_G"),
    ("rim_h", "32 mm", "front rim height above the plate", "RIM_H"),
    ("cap_t", "2 mm", "keeper and hub cap thickness", "CAP_T"),
    ("cbore_d", "1.7 mm", "counterbore for the housing screws", None),
    ("ring_chamfer", "0.5 mm", "chamfer on the ring's two outer edges",
     None),
    ("rail_chamfer", "0.4 mm", "chamfer each side of the ridge under the ring",
     "RAIL_CHAMFER_MM"),
)
STANDOFF_R = 4.5         # bar standoffs: plain columns, no gear on them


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

    for nm, val, note, key in PARAMS:
        adsk.doEvents()
        ctx.up.add(nm, cbs(val), "mm", note)
        # the layout was checked with these heights; refuse to drift
        if key is None:
            continue
        want = RAIL_CHAMFER if key == "RAIL_CHAMFER_MM" else STACK[key]
        if abs(ctx.val(nm) - want * MM) > 1e-9:
            raise RuntimeError("parameter %s = %s disagrees with the "
                               "layout's %s = %s mm" % (nm, val, key, want))

    def zc(expr):
        return depth_cm(ctx, expr)

    xy = root.xYConstructionPlane
    pl_plate = ctx.plane_at_z("plate_t", "plate_top_plane")
    pl_l1 = ctx.plane_at_z(Z_L1, "layer1_plane")
    pl_p1 = ctx.plane_at_z(Z_P1, "post1_top_plane")
    pl_l2 = ctx.plane_at_z(Z_L2, "layer2_plane")
    z_plate, z_l1, z_p1, z_l2 = zc("plate_t"), zc(Z_L1), zc(Z_P1), zc(Z_L2)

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

    # ---- face plate: disc, rim, bosses, rail, pads, posts ----------------
    sk = fixed_sketch(ctx, xy, "plate_disc", 0, circles=[(0, 0, PLATE_R)])
    plate = new_bodies(ctx, ctx.all_profiles(sk), "plate_t",
                       "face_plate")[0]
    sk = fixed_sketch(ctx, pl_plate, "plate_rim", z_plate,
                      circles=[(0, 0, RIM_IN_R), (0, 0, PLATE_R)], want=2)
    join_up(ctx, ring_profile(sk), "rim_h", plate, "plate_rim")
    geared = POSTS_L1 + POSTS_L2 + POSTS_L3
    cx, cy = CENTRE_POST
    sk = fixed_sketch(
        ctx, pl_plate, "plate_bosses", z_plate,
        circles=[(x, y, BOSS_R) for x, y in geared]
        + [(cx, cy, BOSS_R + 1.5)]
        + [(x, y, DRIVE_BOSS_R) for x, y in (MOTORS["a"], MOTORS["b"])])
    join_up(ctx, ctx.all_profiles(sk), "rail_h", plate, "plate_bosses")
    sk = fixed_sketch(ctx, pl_plate, "plate_ring_rail", z_plate,
                      circles=[(0, 0, RING_RAIL[0]), (0, 0, RING_RAIL[1])],
                      want=2)
    join_up(ctx, ring_profile(sk), "rail_h", plate, "plate_ring_rail")
    # The ring's back rests on this ridge and nowhere else. Chamfer both
    # top edges so only a thin crest touches.
    crest_edges = adsk.core.ObjectCollection.create()
    for e in plate.edges:  # fusionhelper: allow R11 — collection add, not a document mutation
        geo = e.geometry
        if geo.curveType != adsk.core.Curve3DTypes.Circle3DCurveType:
            continue
        if abs(geo.center.z - z_l1) < 1e-5 and (
                abs(geo.radius - RING_RAIL[0] * MM) < 1e-5
                or abs(geo.radius - RING_RAIL[1] * MM) < 1e-5):
            crest_edges.add(e)
    if crest_edges.count != 2:
        raise RuntimeError("ridge has %d top edges, expected 2"
                           % crest_edges.count)
    v0 = plate.volume
    cin = root.features.chamferFeatures.createInput2()
    cin.chamferEdgeSets.addEqualDistanceChamferEdgeSet(
        crest_edges, cbs("rail_chamfer"), False)
    cf = root.features.chamferFeatures.add(cin)
    cf.name = "ridge_crest_chamfer"
    if cf.healthState not in healthy or plate.volume >= v0:
        raise RuntimeError("ridge chamfer removed nothing")
    # guide blocks: the ring's edge runs against one upright rib on each;
    # a keeper screws onto each block
    sk = fixed_sketch(ctx, pl_plate, "plate_pads", z_plate, polys=PADS)
    join_up(ctx, ctx.all_profiles(sk), H_POST1, plate, "plate_pads")
    sk = fixed_sketch(ctx, pl_plate, "plate_posts1", z_plate,
                      circles=[(x, y, POST_R) for x, y in POSTS_L1]
                      + [(x, y, STANDOFF_R) for x, y in STANDOFFS])
    join_up(ctx, ctx.all_profiles(sk), H_POST1, plate, "plate_posts1")
    sk = fixed_sketch(ctx, pl_plate, "plate_posts2", z_plate,
                      circles=[(x, y, POST_R) for x, y in POSTS_L2])
    join_up(ctx, ctx.all_profiles(sk), H_POST2, plate, "plate_posts2")
    sk = fixed_sketch(ctx, pl_plate, "plate_posts3", z_plate,
                      circles=[(x, y, POST_R) for x, y in POSTS_L3])
    join_up(ctx, ctx.all_profiles(sk), H_POST3, plate, "plate_posts3")
    # centre post: thick up to layer 2, then a journal for the two wheels
    # in front. Three wheels turn on it, one cap holds them.
    sk = fixed_sketch(ctx, pl_plate, "plate_centre_shoulder", z_plate,
                      circles=[(cx, cy, SHOULDER_R)])
    join_up(ctx, ctx.all_profiles(sk), H_SHOULDER, plate,
            "plate_centre_shoulder")
    sk = fixed_sketch(ctx, pl_l2, "plate_centre_journal", z_l2,
                      circles=[(cx, cy, POST_R)])
    join_up(ctx, ctx.all_profiles(sk), H_JOURNAL, plate,
            "plate_centre_journal")
    # screw pilots, drilled through from the back so they print open
    pilots = geared + [CENTRE_POST] + STANDOFFS + PAD_SCREWS
    sk = fixed_sketch(ctx, xy, "plate_pilots", 0,
                      circles=[(x, y, PILOT_R) for x, y in pilots])
    cut_up(ctx, ctx.all_profiles(sk), "plate_t + " + H_POST3 + " + 1 mm",
           [plate], "plate_pilots", min_frac=0.25)
    sk = fixed_sketch(ctx, xy, "plate_shaft_holes", 0,
                      circles=[(x, y, 2.5)
                               for x, y in (MOTORS["a"], MOTORS["b"])])
    cut_up(ctx, ctx.all_profiles(sk), Z_L1, [plate], "plate_shaft_holes")
    back_screws = (HOUSING["can_screws"] + HOUSING["pod_screws"]
                   + HOUSING["bay_screws"])
    sk = fixed_sketch(ctx, xy, "plate_housing_holes", 0,
                      circles=[(x, y, SCREW_R) for x, y in back_screws])
    cut_up(ctx, ctx.all_profiles(sk), "plate_t", [plate],
           "plate_housing_holes")
    pl_cb = ctx.plane_at_z("plate_t - cbore_d", "cbore_plane")
    sk = fixed_sketch(ctx, pl_cb, "plate_cbores", zc("plate_t - cbore_d"),
                      circles=[(x, y, CBORE_R) for x, y in back_screws])
    cut_up(ctx, ctx.all_profiles(sk), "cbore_d", [plate], "plate_cbores",
           min_frac=0.4)
    print("FH plate %.2f cm3, %d posts, %d pads"
          % (plate.volume, len(pilots) - len(PAD_SCREWS), len(PADS)))

    # ---- outer ring: 144 internal teeth, no axle --------------------------
    g = GEARS["b_ring"]
    sk = fixed_sketch(ctx, pl_l1, "ring_blank", z_l1,
                      circles=[(0, 0, g["tip_int"]), (0, 0, g["r_out"])],
                      want=2)
    ring = new_bodies(ctx, ring_profile(sk), "gear_t", "outer_ring")[0]
    cut_teeth(ring, g["space_int"], g["N_int"], "ring_tooth", pl_l1, z_l1,
              "gear_t")
    # Chamfer the ring's two outer edges. The edge printed on the bed
    # flares outward (elephant's foot), and the guide pads sit only
    # 0.25 mm away: without this the first layer could use up the gap.
    rim_edges = adsk.core.ObjectCollection.create()
    for e in ring.edges:  # fusionhelper: allow R11 — collection add, not a document mutation
        geo = e.geometry
        if geo.curveType == adsk.core.Curve3DTypes.Circle3DCurveType \
                and abs(geo.radius - g["r_out"] * MM) < 1e-5:
            rim_edges.add(e)
    if rim_edges.count != 2:
        raise RuntimeError("ring has %d outer edges, expected 2"
                           % rim_edges.count)
    v0 = ring.volume
    chamfers = root.features.chamferFeatures
    cin = chamfers.createInput2()
    cin.chamferEdgeSets.addEqualDistanceChamferEdgeSet(
        rim_edges, cbs("ring_chamfer"), False)
    cf = chamfers.add(cin)
    cf.name = "ring_outer_chamfer"
    if cf.healthState not in healthy or ring.volume >= v0:
        raise RuntimeError("ring chamfer removed nothing")
    print("FH ring %.2f cm3, %d teeth, band %.2f mm"
          % (ring.volume, g["N_int"], g["r_out"] - g["root_int"]))

    # ---- keepers: one on each pad, overlapping the ring's edge ------------
    sk = fixed_sketch(ctx, pl_p1, "keeper_outlines", z_p1, polys=KEEPERS)
    keepers = new_bodies(ctx, ctx.all_profiles(sk), "cap_t", "keeper")
    sk = fixed_sketch(ctx, pl_p1, "keeper_holes", z_p1,
                      circles=[(x, y, SCREW_R) for x, y in PAD_SCREWS])
    cut_up(ctx, ctx.all_profiles(sk), "cap_t", keepers, "keeper_holes")
    if len(keepers) != len(PADS):
        raise RuntimeError("%d keepers for %d pads"
                           % (len(keepers), len(PADS)))

    # ---- motor B's back-layer gears: built at the origin, then moved -------
    pl_l1_top = ctx.plane_at_z(Z_L1_TOP, "layer1_top_plane")
    z_l1_top = zc(Z_L1_TOP)

    def move_xy(bodies, c, name):
        mv = adsk.core.ObjectCollection.create()
        for b in bodies:  # fusionhelper: allow R11 — collection add, not a document mutation
            mv.add(b)
        mi = root.features.moveFeatures.createInput2(mv)
        mi.defineAsTranslateXYZ(cbs("%.4f mm" % c[0]), cbs("%.4f mm" % c[1]),
                                cbs("0 mm"), True)
        root.features.moveFeatures.add(mi).name = name + "_to_station"

    def pierce(body, name, t_expr, polys=(), circles=()):
        """Windows, lightening holes and bores: disjoint shapes, one cut."""
        if not polys and not circles:
            return
        sk = fixed_sketch(ctx, pl_l1, name + "_pierce", z_l1,
                          polys=polys, circles=circles)
        cut_up(ctx, ctx.all_profiles(sk), t_expr, [body], name + "_pierce")

    def spur(key, name, bore):
        """A layer-1 spur gear at the origin: blank, teeth, windows, and a
        round bore, a hex for a drive key, or no hole yet."""
        gd = GEARS[key]
        sk = fixed_sketch(ctx, pl_l1, name + "_blank", z_l1,
                          circles=[(0, 0, gd["tip"])])
        body = new_bodies(ctx, ctx.all_profiles(sk), "gear_t", name)[0]
        cut_teeth(body, gd["space"], gd["N"], name + "_tooth", pl_l1, z_l1,
                  "gear_t")
        polys = list(gd["windows"])
        circles = list(gd["holes"])
        if bore == "round":
            circles.append((0, 0, gd["bore"]))
        elif bore == "key":
            polys.append(KEY_HOLE)
        pierce(body, name, "gear_t", polys=polys, circles=circles)
        return body

    for key, name in B_GEARS:
        adsk.doEvents()
        gb = spur(key, name, "round")
        move_xy([gb], GEARS[key]["c"], name)
        print("FH %s %dT %.2f cm3" % (name, GEARS[key]["N"], gb.volume))

    # the drive pinion has a hex hole; a separate key with a D bore sits in
    # it on the motor shaft and is the part meant to strip in a jam
    drive = spur("b_drive", "drive_pinion_b", "key")
    sk = fixed_sketch(ctx, pl_l1, "drive_key_b_hex", z_l1, polys=[KEY_HEX])
    key_b = new_bodies(ctx, ctx.all_profiles(sk), "gear_t", "drive_key_b")[0]
    pierce(key_b, "drive_key_b", "gear_t", polys=[KEY_BORE])
    move_xy([drive, key_b], GEARS["b_drive"]["c"], "drive_pinion_b")

    # idler 5 carries the tall pinion that reaches the front layer
    i5 = spur("b_i5", "idler_5", "none")
    gp = GEARS["b_p3"]
    sk = fixed_sketch(ctx, pl_l1_top, "tall_pinion_blank", z_l1_top,
                      circles=[(0, 0, gp["tip"])])
    join_up(ctx, ctx.all_profiles(sk), H_TALL, i5, "tall_pinion_blank")
    cut_teeth(i5, gp["space"], gp["N"], "tall_pinion_tooth", pl_l1_top,
              z_l1_top, H_TALL)
    pierce(i5, "idler_5_bore", "gear_t + " + H_TALL,
           circles=[(0, 0, GEARS["b_i5"]["bore"])])
    move_xy([i5], GEARS["b_i5"]["c"], "idler_5")
    print("FH drive pinion %.2f, key %.2f, idler 5 with pinion %.2f cm3"
          % (drive.volume, key_b.volume, i5.volume))

    # ---- caps on the plain layer-1 posts ---------------------------------
    sk = fixed_sketch(ctx, pl_p1, "cap_low_discs", z_p1,
                      circles=[(x, y, CAP_R) for x, y in CAPS_L1])
    caps = new_bodies(ctx, ctx.all_profiles(sk), "cap_t", "cap_low")
    sk = fixed_sketch(ctx, pl_p1, "cap_low_holes", z_p1,
                      circles=[(x, y, SCREW_R) for x, y in CAPS_L1])
    cut_up(ctx, ctx.all_profiles(sk), "cap_t", caps, "cap_low_holes")
    if len(caps) != len(CAPS_L1):
        raise RuntimeError("%d caps for %d posts" % (len(caps), len(CAPS_L1)))

    # test build: plate, ring, keepers, motor B's back-layer gears with
    # the drive key, and the low caps
    want_bodies = 2 + len(KEEPERS) + len(B_GEARS) + 3 + len(CAPS_L1)
    if root.bRepBodies.count != want_bodies:
        raise RuntimeError("expected %d bodies, found %d"
                           % (want_bodies, root.bRepBodies.count))
    # the fit this test exists to prove, as drawn in the rib sketch
    clear = min(math.hypot(x, y) for x, y in PADS[0]) - g["r_out"]
    print("FH BUILD OK: %d bodies; pad to ring %.2f mm"
          % (root.bRepBodies.count, clear))
