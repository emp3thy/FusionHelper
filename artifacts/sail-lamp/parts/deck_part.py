

# ---- the deck lid and plinth ---------------------------------------------
# The lid that drops into the hull and the plinth the sail stands on, as they
# print: the lid's underside on the bed, X from the stern to the bow, Y to
# port, one body.
#
# The lid's outline (LID) is fixed art from hull_geom. Everything that belongs
# to the sail is drawn against two upright datum planes through the mast:
# sail_plane, which holds the sail's axis u, and cross_plane, square to it.
# Their traces in a sketch are the lines its dimensions start from, so the
# plinth, the slot and the holes turn with yaw and move with mast_x. The four
# pilot holes for the deck bolts sit square to the hull, on the posts' centres.

LID_TOL_MM = 0.05
LEAN_TOL_MM = 0.03           # the lean between the two heights, and the ends
HOLE_TOL_MM = 0.05


def sail_mm(ctx, x, y):
    """A point of the hull's, in mm, along the sail from the mast (u) and
    through it to port (v)."""
    a, dx = ctx.val("yaw"), x - 10 * ctx.val("mast_x")
    return dx * math.cos(a) - y * math.sin(a), dx * math.sin(a) + y * math.cos(a)


def sail_point(ctx, sk, u_cm, v_cm, z_cm):
    """A sketch's own coordinates for a point given along the sail."""
    a = ctx.val("yaw")
    x = ctx.val("mast_x") + u_cm * math.cos(a) + v_cm * math.sin(a)
    y = v_cm * math.cos(a) - u_cm * math.sin(a)
    return sk.modelToSketchSpace(adsk.core.Point3D.create(x, y, z_cm))


def turned_plane(ctx, axis, angle, base, name):
    pin = ctx.planes.createInput()
    pin.setByAngle(axis, ctx.cbs(angle), base)
    plane = ctx.planes.add(pin)
    plane.name = name
    return plane


def drawn(sk, profiles):
    if not sk.isFullyConstrained:
        raise RuntimeError("%s not fully constrained" % sk.name)
    if sk.profiles.count != profiles:
        raise RuntimeError("%s has %d profiles, want %d" % (sk.name, sk.profiles.count, profiles))
    return sk


def mast_axis(ctx):
    """An upright line at the mast, as tall as the part. It is drawn, not made
    from two planes: Fusion turns such an axis end for end the first time it
    is rebuilt, and a plane set by angle about it then turns the other way."""
    sk = ctx.root.sketches.add(ctx.root.xZConstructionPlane)
    sk.name = "mast_axis"
    x, tall = ctx.val("mast_x"), "lid_t + plinth_h"
    foot, head = [sk.modelToSketchSpace(adsk.core.Point3D.create(x, 0, z)) for z in (0, ev_cm(ctx, tall))]
    line = sk.sketchCurves.sketchLines.addByTwoPoints(foot, head)
    line.isConstruction = True
    sk.geometricConstraints.addVertical(line)
    sk.geometricConstraints.addHorizontalPoints(sk.originPoint, line.startSketchPoint)
    text = adsk.core.Point3D.create(head.x + 0.4, head.y + 0.4, 0)
    for orient, expr in ((ctx.dims_or.HorizontalDimensionOrientation, "mast_x"),
                         (ctx.dims_or.VerticalDimensionOrientation, tall)):
        dim = sk.sketchDimensions.addDistanceDimension(sk.originPoint, line.endSketchPoint, orient, text)
        dim.parameter.expression = expr
    drawn(sk, 0)
    for point, z in ((line.startSketchPoint, 0.0), (line.endSketchPoint, ev_cm(ctx, tall))):
        at = sk.sketchToModelSpace(point.geometry)
        if max(abs(at.x - x), abs(at.y), abs(at.z - z)) > 1e-6:
            raise RuntimeError("mast_axis runs through %.3f, %.3f, %.3f mm" % (10 * at.x, 10 * at.y, 10 * at.z))
    return line


def sail_datums(ctx):
    """(sail_plane, cross_plane). Which way round Fusion takes a positive
    angle is its own affair; the plane's normal says whether it is right."""
    axis, a = mast_axis(ctx), ctx.val("yaw")
    for angle in ("0 deg - yaw", "yaw"):
        adsk.doEvents()
        sail = turned_plane(ctx, axis, angle, ctx.root.xZConstructionPlane, "sail_plane")
        n = sail.geometry.normal
        if abs(n.z) < 1e-6 and abs(n.x * math.cos(a) - n.y * math.sin(a)) < 1e-6:
            print("FH sail_plane: angle '%s', normal %.4f, %.4f" % (angle, n.x, n.y))
            break
        sail.deleteMe()
    else:
        raise RuntimeError("no plane at yaw either way round holds the sail's axis")
    cross = turned_plane(ctx, axis, "90 deg", sail, "cross_plane")
    n = cross.geometry.normal
    if abs(n.x * math.sin(a) + n.y * math.cos(a)) > 1e-6:
        raise RuntimeError("cross_plane is not square to the sail: normal %.4f, %.4f" % (n.x, n.y))
    return sail, cross


def sail_sketch(ctx, plane, name, datums):
    """A sketch with the traces of the two datum planes in it: (sketch, the
    line along the sail, the line across it)."""
    sk = ctx.root.sketches.add(plane)
    sk.name = name
    traces = []
    for datum in datums:
        adsk.doEvents()
        made = [adsk.fusion.SketchLine.cast(e) for e in sk.project2([datum], True)]
        if len(made) != 1 or not made[0]:
            raise RuntimeError("%s: %s left %d traces, want one line" % (name, datum.name, len(made)))
        made[0].isConstruction = True
        traces.append(made[0])
    return sk, traces[0], traces[1]


def sail_rect(ctx, plane, z_expr, name, datums, sides):
    """A rectangle square to the sail. sides are its distances from the mast:
    aft, forward, to starboard, to port. Each must be above nought, for a
    dimension has no sign."""
    sk, along, across = sail_sketch(ctx, plane, name, datums)
    aft, fwd, stbd, port = [ev_cm(ctx, s) for s in sides]
    if min(aft, fwd, stbd, port) <= 0:
        raise RuntimeError("%s does not reach round the mast: %s" % (name, sides))
    z = ev_cm(ctx, z_expr)
    a, b, c, d = [sail_point(ctx, sk, u, v, z)
                  for u, v in ((-aft, -stbd), (fwd, -stbd), (fwd, port), (-aft, port))]
    lines = sk.sketchCurves.sketchLines
    stbd_ln = lines.addByTwoPoints(a, b)
    fwd_ln = lines.addByTwoPoints(stbd_ln.endSketchPoint, c)
    port_ln = lines.addByTwoPoints(fwd_ln.endSketchPoint, d)
    aft_ln = lines.addByTwoPoints(port_ln.endSketchPoint, stbd_ln.startSketchPoint)
    for ln, trace in ((stbd_ln, along), (port_ln, along), (aft_ln, across), (fwd_ln, across)):
        sk.geometricConstraints.addParallel(ln, trace)
    for ln, trace, expr in ((aft_ln, across, sides[0]), (fwd_ln, across, sides[1]),
                            (stbd_ln, along, sides[2]), (port_ln, along, sides[3])):
        mid = ln.startSketchPoint.geometry
        dim = sk.sketchDimensions.addOffsetDimension(
            trace, ln, adsk.core.Point3D.create(mid.x + 0.3, mid.y + 0.3, 0))
        dim.parameter.expression = expr
    return drawn(sk, 1)


def sail_circles(ctx, plane, name, datums, dia, at):
    """Circles on the sail's axis. at holds (side, distance): +1 is forward of
    the mast, -1 aft of it."""
    sk, along, across = sail_sketch(ctx, plane, name, datums)
    for k, (side, dist) in enumerate(at):
        adsk.doEvents()
        near = sail_point(ctx, sk, side * ev_cm(ctx, dist) + 0.013 + 0.004 * k, 0.019 + 0.006 * k, 0)
        circle = sk.sketchCurves.sketchCircles.addByCenterRadius(near, ctx.val(dia) / 2)
        text = adsk.core.Point3D.create(near.x + 0.4, near.y + 0.6, 0)
        sk.geometricConstraints.addCoincident(circle.centerSketchPoint, along)
        dim = sk.sketchDimensions.addOffsetDimension(across, circle.centerSketchPoint, text)
        dim.parameter.expression = dist
        dim = sk.sketchDimensions.addDiameterDimension(circle, text)
        dim.parameter.expression = dia
    return drawn(sk, len(at))


def lid_sketch(ctx):
    """The lid's underside outline, run past both ends: a spline up each
    side, a straight line at each end."""
    sk = ctx.root.sketches.add(ctx.root.xYConstructionPlane)
    sk.name = "lid_outline"
    n = len(LID) // 2
    port = art_spline(sk, [(x, y, 0.0) for x, y in LID[:n]])
    stbd = art_spline(sk, [(x, y, 0.0) for x, y in LID[n:]])
    lines = sk.sketchCurves.sketchLines
    lines.addByTwoPoints(port.endSketchPoint, stbd.startSketchPoint)
    lines.addByTwoPoints(stbd.endSketchPoint, port.startSketchPoint)
    return finish_art(sk)


def lid_side_sketch(ctx):
    """What the lid keeps of the side view: the stern end upright, the bow
    end leaning with the stem."""
    sk = ctx.root.sketches.add(ctx.root.xZConstructionPlane)
    sk.name = "lid_side_view"
    lines = sk.sketchCurves.sketchLines
    at = [sk.modelToSketchSpace(adsk.core.Point3D.create(x * 0.1, 0, z * 0.1)) for x, z in LID_SIDE]
    first = lines.addByTwoPoints(at[0], at[1])
    end = first.endSketchPoint
    for near in at[2:]:
        adsk.doEvents()
        end = lines.addByTwoPoints(end, near).endSketchPoint
    lines.addByTwoPoints(end, first.startSketchPoint)
    return finish_art(sk)


def lid_and_plinth(ctx, top, datums):
    """The lid's edge leans out with the hull's sides, so that it stands the
    same distance from them at every height; its ends are then cut to the
    side view (the owner's decision, 2027-01-01)."""
    up, solid = "0 deg", ctx.ops.NewBodyFeatureOperation
    f = tapered(ctx, lid_sketch(ctx), "lid_t", "side_lean", solid, None, "lid")
    if f.bodies.count != 1:
        raise RuntimeError("the lid made %d bodies, want 1" % f.bodies.count)
    body = f.bodies.item(0)
    inp = ctx.extrudes.createInput(ctx.all_profiles(lid_side_sketch(ctx)), ctx.ops.IntersectFeatureOperation)
    inp.setSymmetricExtent(ctx.cbs(ACROSS), True)
    inp.participantBodies = [body]
    feature_ok(ctx, ctx.extrudes.add(inp), "lid_ends")
    if ctx.root.bRepBodies.count != 1:
        raise RuntimeError("expected 1 body, found %d" % ctx.root.bRepBodies.count)
    body.name = NAME
    before = fine_mm3(body)
    expect_close("lid", before, EXPECT["lid_mm3"], 0.001)

    sk = sail_rect(ctx, top, "lid_t", "plinth", datums, PLINTH_SIDES)
    tapered(ctx, sk, "plinth_h", up, ctx.ops.JoinFeatureOperation, [body], "plinth_join")
    expect_close("plinth", fine_mm3(body) - before, EXPECT["plinth_mm3"], 0.001)
    expect_bbox("deck_solid", body, EXPECT["bbox_mm"])
    return body


def cut_openings(ctx, body, bed, top, datums):
    """The slot through the plinth, which leaves the lid under it for the
    tenon to stand on; the rest up from the lid's underside."""
    def cut(sk, height, name, want):
        before = fine_mm3(body)
        tapered(ctx, sk, height, "0 deg", ctx.ops.CutFeatureOperation, [body], name)
        expect_close(name, before - fine_mm3(body), EXPECT[want], 0.002)

    cut(sail_rect(ctx, top, "lid_t", "tenon_slot", datums, SLOT_SIDES),
        "plinth_h", "tenon_slot_cut", "slot_mm3")
    cut(sail_circles(ctx, bed, "mast_bolt", datums, "deck_clear_d", ((1, "bolt_u"),)),
        "lid_t", "mast_bolt_cut", "mast_bolt_mm3")
    cut(sail_rect(ctx, bed, "0 mm", "wire_hole", datums, WIRE_SIDES),
        "lid_t", "wire_hole_cut", "wire_mm3")
    cut(sail_circles(ctx, bed, "boom_bolts", datums, "deck_clear_d",
                     ((-1, "boom_bolt_off"), (1, "boom_bolt_off"))),
        "lid_t + plinth_h", "boom_bolts_cut", "boom_bolts_mm3")
    cut(circles(ctx, bed, "0 mm", "deck_pilot_d", "deck_pilots", POSTS),
        "deck_pilot_l", "deck_pilots_cut", "deck_pilots_mm3")


def level_faces(body, z_mm):
    """The body's flat faces that lie at one height."""
    return [f for f in body.faces if isinstance(f.geometry, adsk.core.Plane)
            and abs(10 * f.boundingBox.minPoint.z - z_mm) < 1e-3
            and abs(10 * f.boundingBox.maxPoint.z - z_mm) < 1e-3]


def corners_mm(loop):
    """The corners of a loop of straight edges."""
    return sorted(set((round(10 * v.geometry.x, 4), round(10 * v.geometry.y, 4))
                      for e in loop.edges for v in (e.startVertex, e.endVertex)))


def outer_corners(face):
    return corners_mm([lp for lp in face.loops if lp.isOuter][0])


def underside_holes(body):
    """What opens in the lid's underside: the round holes as (radius, (x, y))
    and the corners of the others, in mm."""
    faces = level_faces(body, 0.0)
    if len(faces) != 1:
        raise RuntimeError("the lid has %d faces on the bed, want 1" % len(faces))
    round_ones, others = [], []
    for loop in faces[0].loops:
        if loop.isOuter:
            continue
        rims = [e.geometry for e in loop.edges if isinstance(e.geometry, adsk.core.Circle3D)]
        if len(rims) == loop.edges.count == 1:
            round_ones += [(10 * c.radius, (10 * c.center.x, 10 * c.center.y)) for c in rims]
        else:
            others.append(corners_mm(loop))
    return round_ones, others


def expect_points(name, got, want, tol):
    """Every wanted point has one of its own among those measured. Returns
    them, in the order wanted."""
    left, found = list(got), []
    for w in want:
        if not left:
            break
        near = min(left, key=lambda p: math.hypot(p[0] - w[0], p[1] - w[1]))
        left.remove(near)
        found.append(near)
    off = [math.hypot(p[0] - w[0], p[1] - w[1]) for p, w in zip(found, want)]
    print("FH %s: %s, off by %s mm" % (name, [(round(x, 3), round(y, 3)) for x, y in found],
                                       [round(v, 4) for v in off]))
    if len(got) != len(want) or max(off) > tol:
        raise RuntimeError("FH check %s: got %s want %s within %.2f mm" % (name, got, want, tol))
    return [(round(x, 3), round(y, 3)) for x, y in found]


def measure_openings(ctx, body):
    """The holes' centres as built against hull_geom's, and the corners of
    the plinth, the slot and the wire hole."""
    lid_t, tall = 10 * ctx.val("lid_t"), 10 * ev_cm(ctx, "lid_t + plinth_h")
    round_ones, others = underside_holes(body)
    clear, pilot = 5 * ctx.val("deck_clear_d"), 5 * ctx.val("deck_pilot_d")
    clears = [at for r, at in round_ones if abs(r - clear) < 1e-3]
    pilots = [at for r, at in round_ones if abs(r - pilot) < 1e-3]
    if len(clears) + len(pilots) != len(round_ones) or len(others) != 1:
        raise RuntimeError("unexpected openings in the underside: %s, %s" % (round_ones, others))
    # the mast bolt's hole stops at the slot's floor; the boom bolts' go up
    # through the plinth
    tops = [(x, y, top) for x, y, top in bores_mm(ctx, "deck_clear_d")]
    short = [(x, y) for x, y, top in tops if abs(top - lid_t) < 1e-3]
    through = [(x, y) for x, y, top in tops if abs(top - tall) < 1e-3]
    if len(clears) != len(tops) or len(short) + len(through) != len(tops):
        raise RuntimeError("the bolt holes end at the wrong heights: %s" % tops)
    centres = {
        "mast_bolt": expect_points("mast_bolt", short, [HOLES["mast_bolt"]], HOLE_TOL_MM),
        "boom_bolts": expect_points("boom_bolts", through, HOLES["boom_bolts"], HOLE_TOL_MM),
        "deck_pilots": expect_points("deck_pilots", pilots, HOLES["deck_pilots"], HOLE_TOL_MM)}
    expect_points("wire_corners", others[0], EXPECT["wire_corners_mm"], HOLE_TOL_MM)
    middle = tuple(sum(p[i] for p in others[0]) / len(others[0]) for i in (0, 1))
    centres["wire"] = expect_points("wire", [middle], [HOLES["wire"]], HOLE_TOL_MM)

    floor = [f for f in level_faces(body, lid_t)
             if f.boundingBox.maxPoint.x - f.boundingBox.minPoint.x < 2 * ctx.val("tenon_w")]
    crown = level_faces(body, tall)
    if len(floor) != 1 or len(crown) != 1:
        raise RuntimeError("the slot has %d floors and the plinth %d tops, want 1 and 1"
                           % (len(floor), len(crown)))
    expect_points("slot_corners", outer_corners(floor[0]), EXPECT["slot_corners_mm"], HOLE_TOL_MM)
    expect_points("plinth_corners", outer_corners(crown[0]), PLINTH, HOLE_TOL_MM)
    return centres


def lid_half_widths(ctx, body):
    """From outside each side in to the lid's edge, near the underside and
    near the top: [[half widths low], [half widths high]]. The edge leans,
    so the two differ."""
    out, got = 60.0, []
    for z, want in zip(LID_Z, EXPECT["lid_half_mm"]):
        port, stbd = [[out - wall_along(body, (x, side * out, z), (0, -side, 0))[0] for x in LID_X]
                      for side in (1, -1)]
        expect_each("lid_half_mm port, %.1f mm up" % z, port, want, LID_TOL_MM)
        expect_each("lid_half_mm starboard, %.1f mm up" % z, stbd, want, LID_TOL_MM)
        got.append(port)
    lean = [high - low for low, high in zip(*got)]
    want = (LID_Z[1] - LID_Z[0]) * math.tan(ctx.val("side_lean"))
    if any(abs(v - want) > LEAN_TOL_MM for v in lean):
        raise RuntimeError("the lid's edge leans out by %s mm between the two heights, want %.3f" % (lean, want))
    return got


def lid_end_faces(ctx, body):
    """Where the lid ends on the centreline at the same two heights:
    [[stern x, bow x] low, [stern x, bow x] high]."""
    got = []
    for z, want in zip(LID_Z, EXPECT["lid_ends_mm"]):
        aft = wall_along(body, (want[0] - 10, 0.0, z), (1, 0, 0), through=False)[0] + want[0] - 10
        fwd = want[1] + 10 - wall_along(body, (want[1] + 10, 0.0, z), (-1, 0, 0), through=False)[0]
        expect_each("lid_ends_mm, %.1f mm up" % z, [aft, fwd], want, LEAN_TOL_MM)
        got.append([aft, fwd])
    return got


def prove_turn(ctx):
    """The sail keeps its turn, and its forward end, when the mast is moved or
    turned: step each, read the bolt holes back along the new axis, put it
    back and read them again."""
    want = sorted(10 * ev_cm(ctx, e) for e in ("0 mm - boom_bolt_off", "bolt_u", "boom_bolt_off"))

    def check(when):
        at = sorted(sail_mm(ctx, x, y) for x, y, _top in bores_mm(ctx, "deck_clear_d"))
        if len(at) != len(want) or any(abs(u - w) > 1e-2 or abs(v) > 1e-2 for (u, v), w in zip(at, want)):
            raise RuntimeError("the bolt holes leave the sail's axis with %s: %s, want %s" % (when, at, want))

    for name, step in (("mast_x", "1 mm"), ("yaw", "1 deg")):
        adsk.doEvents()
        p = ctx.up.itemByName(name)
        was = p.expression
        p.expression = "( %s ) + %s" % (was, step)  # fusionhelper: allow R5 — nothing held is used again; bores_mm looks the body up afresh
        check("%s stepped" % name)
        p.expression = was  # fusionhelper: allow R5 — restores the value; the body is looked up afresh after it
        check("%s put back" % name)
    expect_healthy(ctx)
    print("FH the turn holds with mast_x and yaw stepped and put back")


def run(_context: str):
    app = adsk.core.Application.get()
    ctx = BuildCtx(app)
    root = ctx.root
    add_params(ctx, PARAMS)
    datums = sail_datums(ctx)
    bed = root.xYConstructionPlane
    top = ctx.plane_at_z("lid_t", "lid_top")
    body = lid_and_plinth(ctx, top, datums)
    cut_openings(ctx, body, bed, top, datums)

    # ---- whole-part checks ----------------------------------------------
    if root.bRepBodies.count != 1 or body.lumps.count != 1:
        raise RuntimeError("expected 1 body in one piece, found %d" % root.bRepBodies.count)
    size = expect_bbox(NAME, body, EXPECT["bbox_mm"])
    if abs(body.boundingBox.minPoint.z) > 1e-4:
        raise RuntimeError("the lid does not lie on the bed")
    centres = measure_openings(ctx, body)
    half = lid_half_widths(ctx, body)
    ends = lid_end_faces(ctx, body)
    # nothing overhangs but the ceilings of the pilot holes, which bridge
    ceiling = round(10 * ctx.val("deck_pilot_l"), 2)
    low = downward_faces(body, 0.1, size[2] + 1)
    if low != [(-1.0, ceiling)] * len(POSTS):
        raise RuntimeError("the deck overhangs past 45 degrees: %s" % low[:8])
    white = appearance(ctx, *WHITE)
    if white:
        body.appearance = white
    expect_healthy(ctx)
    total, faces = fine_mm3(body), body.faces.count

    # These also rebuild the body, which the liveness sweep needs (see
    # fine_mm3). No fine_mm3 after this line.
    prove_turn(ctx)
    tall_mm = 10 * ev_cm(ctx, "lid_t + plinth_h")
    prove_symmetric(ctx, "boom_bolt_off", lambda: [
        sail_mm(ctx, x, y)[0] for x, y, z in bores_mm(ctx, "deck_clear_d") if abs(z - tall_mm) < 1e-3])
    prove_posts(ctx, "deck_pilot_d")
    report(NAME, bbox_mm=[round(v, 2) for v in size], volume_mm3=round(total, 1), faces=faces,
           mass_g=round(total * 1.27e-3, 1), lid_half_mm=[[round(v, 3) for v in row] for row in half],
           lid_ends_mm=[[round(v, 3) for v in row] for row in ends],
           centres_mm=centres, bridged_ceilings=len(low))
