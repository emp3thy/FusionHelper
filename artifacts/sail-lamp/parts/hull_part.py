

# ---- the hull ------------------------------------------------------------
# The yacht hull as it prints: flat bottom on the bed, X from the stern (0)
# to the bow, Y to port, open at the top.
#
# The outline on the bed (BOTTOM) and the side view (PROFILE) are fixed art
# from hull_geom. The outline is extruded up with the sides leaning out, the
# side view keeps what lies inside it, then the solid is chamfered, shelled
# and given its deck posts, the controller board's pillars and the two holes
# in the transom. Last it is cut at the waterline into two bodies, hull_under
# and hull_topsides. The posts and the pillars belong to hull_under all the
# way up.

WALL_TOL_MM = 0.15


def bottom_sketch(ctx):
    """The outline on the bed: a spline up each side, meeting at the bow's
    point (one spline through that corner would ripple), and the transom."""
    sk = ctx.root.sketches.add(ctx.root.xYConstructionPlane)
    sk.name = "hull_bottom"
    bow = BOTTOM.index(max(BOTTOM))
    port = art_spline(sk, [(x, y, 0.0) for x, y in BOTTOM[:bow + 1]])
    stbd = art_spline(sk, [(x, y, 0.0) for x, y in BOTTOM[bow + 1:]], port.endSketchPoint)
    sk.sketchCurves.sketchLines.addByTwoPoints(stbd.endSketchPoint, port.startSketchPoint)
    return finish_art(sk)


def profile_sketch(ctx):
    """The side view, all straight lines: the top is one edge from the bow to
    the transom, so the hull's top is one flat face."""
    sk = ctx.root.sketches.add(ctx.root.xZConstructionPlane)
    sk.name = "hull_profile"
    bow = PROFILE.index(max(PROFILE))
    lines = sk.sketchCurves.sketchLines
    ends = [sk.modelToSketchSpace(adsk.core.Point3D.create(x * 0.1, 0, z * 0.1)) for x, z in PROFILE[bow:]]
    if len(ends) != 2:
        raise RuntimeError("the hull's top has %d corners, want 2" % len(ends))
    sheer = lines.addByTwoPoints(ends[0], ends[1])
    at = sheer.endSketchPoint
    for x, z in PROFILE[:bow]:
        adsk.doEvents()
        near = sk.modelToSketchSpace(adsk.core.Point3D.create(x * 0.1, 0, z * 0.1))
        at = lines.addByTwoPoints(at, near).endSketchPoint
    lines.addByTwoPoints(at, sheer.startSketchPoint)
    return finish_art(sk)


def bottom_side_edge(body, side):
    """The long curved edge where one side meets the bed (side +1 is port)."""
    found = []
    for e in body.edges:
        a, b, bb = e.startVertex.geometry, e.endVertex.geometry, e.boundingBox
        if abs(a.z) < 1e-5 and abs(b.z) < 1e-5 and bb.maxPoint.x - bb.minPoint.x > 5 and side * a.y > 0:
            found.append(e)
    if len(found) != 1:
        raise RuntimeError("found %d bottom edges on side %+d, want 1" % (len(found), side))
    return found[0]


def chamfer_side(ctx, body, side, name):
    """A chamfer bilge_c tall, 45 degrees to the bed. The side leans, so equal
    distances would lie flatter than that: up the side it takes the height
    over the lean's cosine, along the bed the height less the lean's run.
    Which face the first distance is laid on is Fusion's choice; the result
    is measured, and turned round if it is the wrong one."""
    up_side = ctx.cbs("bilge_c / cos( side_lean )")
    on_bed = ctx.cbs("bilge_c * ( 1 - tan( side_lean ) )")
    seen = []
    for flipped in (True, False):
        adsk.doEvents()
        edges = adsk.core.ObjectCollection.create()
        edges.add(bottom_side_edge(body, side))
        ci = ctx.root.features.chamferFeatures.createInput2()
        ci.chamferEdgeSets.addTwoDistancesChamferEdgeSet(edges, up_side, on_bed, flipped, False)
        f = feature_ok(ctx, ctx.root.features.chamferFeatures.add(ci), name)
        top = max(10 * v.geometry.z for face in f.faces for v in face.vertices)
        flattest = min(nrm.z for face in f.faces for _at, nrm in face_samples(face, 40, 3))
        seen.append((round(top, 3), round(flattest, 4)))
        if flattest >= OVERHANG_LIMIT and abs(top - 10 * ctx.val("bilge_c")) < 0.02:
            print("FH %s: top at %.3f mm, normal z %.4f, flipped %s" % (name, top, flattest, flipped))
            return f
        f.deleteMe()
    raise RuntimeError("%s is not 45 degrees either way round: (top mm, normal z) %s" % (name, seen))


def sheer_face(ctx, body):
    """The open top: the one face above hull_h - 1 mm that faces up all over."""
    floor_cm = ev_cm(ctx, "hull_h - 1 mm")
    found = [f for f in body.faces
             if f.boundingBox.minPoint.z > floor_cm
             and all(nrm.z > 0 for _at, nrm in face_samples(f, 9, 3))]
    if len(found) != 1:
        raise RuntimeError("found %d faces for the sheer, want 1" % len(found))
    return found[0]


def end_wall(body, p, q):
    """Thickness on the centreline of the end wall whose outer face runs from
    p up to q in the side view, square to it at half height."""
    dx, dz = q[0] - p[0], q[1] - p[1]
    size = math.hypot(dx, dz)
    out = (-dz / size, dx / size) if p[0] < 100 else (dz / size, -dx / size)
    mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
    start = (mid[0] - 10 * out[0], 0.0, mid[1] - 10 * out[1])
    enter, leave = wall_along(body, start, (out[0], 0.0, out[1]))
    if abs(leave - 10) > WALL_TOL_MM:
        raise RuntimeError("end face is %.3f mm from where the side view puts it" % (leave - 10))
    return leave - enter


def outer_solid(ctx):
    """The hull before anything is taken out of it."""
    root = ctx.root
    sk = bottom_sketch(ctx)
    f = tapered(ctx, sk, TALL, "side_lean", ctx.ops.NewBodyFeatureOperation, None, "hull_sides")
    if f.bodies.count != 1:
        raise RuntimeError("hull_sides made %d bodies, want 1" % f.bodies.count)
    body = f.bodies.item(0)
    bb = body.boundingBox
    widest = 10 * bb.maxPoint.y - max(y for _x, y in BOTTOM)
    if abs(widest - 10 * ev_cm(ctx, TALL) * math.tan(ctx.val("side_lean"))) > 0.05 or bb.minPoint.z < -1e-4:
        raise RuntimeError("the sides do not lean out by side_lean: %.3f mm at the top" % widest)

    sk = profile_sketch(ctx)
    inp = ctx.extrudes.createInput(ctx.all_profiles(sk), ctx.ops.IntersectFeatureOperation)
    inp.setSymmetricExtent(ctx.cbs(ACROSS), True)
    inp.participantBodies = [body]
    feature_ok(ctx, ctx.extrudes.add(inp), "hull_side_view")
    if root.bRepBodies.count != 1:
        raise RuntimeError("expected 1 body, found %d" % root.bRepBodies.count)
    body.name = NAME
    expect_bbox("hull_outer", body, EXPECT["bbox_mm"])
    expect_close("hull_outer", mm3(body), EXPECT["hull_outer_mm3"], 0.01)
    return body


def chamfer(ctx, body):
    # only along the sides: the counter and the stem already rise at 45
    # degrees, and a chamfer at their feet would be flatter than that
    before = mm3(body)
    run = sum(10 * bottom_side_edge(body, side).length for side in (1, -1))
    c, lean = 10 * ctx.val("bilge_c"), ctx.val("side_lean")
    chamfer_side(ctx, body, 1, "bilge_port")
    chamfer_side(ctx, body, -1, "bilge_starboard")
    expect_close("hull_bilge", before - mm3(body), run * c * c * (1 - math.tan(lean)) / 2, 0.05)


def shell(ctx, body):
    faces = adsk.core.ObjectCollection.create()
    faces.add(sheer_face(ctx, body))
    si = ctx.root.features.shellFeatures.createInput(faces, False)
    si.insideThickness = ctx.cbs("hull_wall")
    feature_ok(ctx, ctx.root.features.shellFeatures.add(si), "hull_shell")
    enter, leave = wall_along(body, (CAVITY_X[1], 0.0, 20.0), (0, 0, -1))
    expect_each("hull_floor", [leave - enter, leave], [10 * ctx.val("hull_wall"), 20.0], 0.01)


def combine(ctx, target, tool_bodies, operation, keep, name):
    tools = adsk.core.ObjectCollection.create()
    for b in tool_bodies:  # fusionhelper: allow R11 — collection add, not a document mutation
        tools.add(b)
    ci = ctx.root.features.combineFeatures.createInput(target, tools)
    ci.operation = operation
    ci.isKeepToolBodies = keep
    return feature_ok(ctx, ctx.root.features.combineFeatures.add(ci), name)


def upright_blanks(ctx, body, name, dia, height, centres):
    """Round uprights as bodies of their own, cut out of a copy of the hull
    while it is still solid: from the bed up, but never outside the hull,
    which slopes up under the bow."""
    root = ctx.root
    have = [b.name for b in root.bRepBodies]
    root.features.copyPasteBodies.add(body)
    copy = [b for b in root.bRepBodies if b.name not in have]
    if len(copy) != 1:
        raise RuntimeError("copying the solid left %d new bodies, want 1" % len(copy))
    sk = circles(ctx, root.xYConstructionPlane, "0 mm", dia, "%ss" % name, centres)
    tapered(ctx, sk, height, "0 deg", ctx.ops.IntersectFeatureOperation, copy, "%s_blanks" % name)
    made = [b for b in root.bRepBodies if b.name not in have]
    if len(made) != len(centres):
        raise RuntimeError("found %d of %s, want %d" % (len(made), name, len(centres)))
    for k, b in enumerate(made):
        b.name = "%s_%d" % (name, k + 1)
    return made


def trim_feet(ctx, body, uprights):
    """Cut the shelled hull out of each upright: what is left of it starts on
    the hull's inner surface."""
    before = ctx.root.bRepBodies.count
    for b in uprights:
        adsk.doEvents()
        combine(ctx, b, [body], ctx.ops.CutFeatureOperation, True, "%s_foot" % b.name)
    if ctx.root.bRepBodies.count != before or any(b.lumps.count != 1 for b in uprights):
        raise RuntimeError("an upright is not in one piece inside the hull")


def deck_posts(ctx, body, posts):
    """Join the posts on and bore them. They are kept as bodies too, bored the
    same, for the waterline cut."""
    bed = ctx.root.xYConstructionPlane
    before = fine_mm3(body)
    combine(ctx, body, posts, ctx.ops.JoinFeatureOperation, True, "deck_posts_join")
    expect_close("hull_posts", fine_mm3(body) - before, EXPECT["posts_mm3"], 0.002)

    before = fine_mm3(body)
    cut, both = ctx.ops.CutFeatureOperation, [body] + posts
    sk = circles(ctx, bed, "0 mm", "deck_bore_d", "deck_bores", POSTS)
    tapered(ctx, sk, "deck_bore_h", "0 deg", cut, both, "deck_bores_cut")
    shoulder = ctx.plane_at_z("deck_bore_h", "bore_shoulder")
    sk = circles(ctx, shoulder, "deck_bore_h", "deck_bore_d", "bore_cones", POSTS)
    tapered(ctx, sk, "( deck_bore_d - deck_clear_d ) / 2", "-45 deg", cut, both, "bore_cones_cut")
    sk = circles(ctx, bed, "0 mm", "deck_clear_d", "bolt_holes", POSTS)
    tapered(ctx, sk, "hull_h - lid_t + 1 mm", "0 deg", cut, both, "bolt_holes_cut")
    expect_close("hull_bores", before - fine_mm3(body), EXPECT["bores_mm3"], 0.002)


def ctrl_pillars(ctx, body, pillars):
    """Drill the board's pillars and join them on. They are kept as bodies
    too, for the waterline cut."""
    cut = ctx.ops.CutFeatureOperation
    whole = sum(fine_mm3(b) for b in pillars)
    expect_close("ctrl_pillars", whole, EXPECT["ctrl_bosses_mm3"], 0.002)

    top = ctx.plane_at_z("ctrl_z", "ctrl_board_underside")
    sk = circles(ctx, top, "ctrl_z", "ctrl_pilot_d", "ctrl_pilots", BOSSES)
    inp = ctx.extrudes.createInput(ctx.all_profiles(sk), cut)
    inp.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(ctx.cbs("ctrl_pilot_l")),
                         ctx.dirs.NegativeExtentDirection)
    inp.participantBodies = pillars
    feature_ok(ctx, ctx.extrudes.add(inp), "ctrl_pilots_cut")
    drilled = sum(fine_mm3(b) for b in pillars)
    expect_close("ctrl_pilots", whole - drilled, EXPECT["ctrl_pilots_mm3"], 0.002)

    before = fine_mm3(body)
    combine(ctx, body, pillars, ctx.ops.JoinFeatureOperation, True, "ctrl_pillars_join")
    expect_close("ctrl_pillars_joined", fine_mm3(body) - before, drilled, 0.002)

    # nothing of the forward pair shows through the stem they stand over
    outside = adsk.fusion.PointContainment.PointOutsidePointContainment
    r, foot = 5 * ctx.val("ctrl_boss_d"), [p for p in PROFILE if p[0] > CAVITY_X[2]]
    for x, y, _xn, _yn in BOSSES:
        for px in (x - r, x, x + r):
            under = max([0.0] + [q[1] + (p[1] - q[1]) * (px - q[0]) / (p[0] - q[0])
                                 for q, p in zip(foot, foot[1:]) if q[0] <= px < p[0]])
            for off, want_out in ((-0.1, True), (0.1, False)):
                at = adsk.core.Point3D.create(0.1 * px, 0.1 * y, 0.1 * (under + off))
                if (body.pointContainment(at) == outside) != want_out:
                    raise RuntimeError("the hull's outside has moved under a pillar at %.1f, %.1f" % (px, y))


def transom_face(body):
    """The transom's outer face: flat, looking aft and a little up."""
    found = [f for f in body.faces if isinstance(f.geometry, adsk.core.Plane)
             and all(nrm.x < -0.9 and nrm.z > 0.1 for _at, nrm in face_samples(f))]
    if len(found) != 1:
        raise RuntimeError("found %d faces for the transom, want 1" % len(found))
    return found[0]


def on_transom(face, y_mm, z_mm):
    """The point of the transom's outer plane at that y and height, in cm."""
    o, n = face.geometry.origin, face.geometry.normal
    if abs(n.y) > 1e-6:
        raise RuntimeError("the transom is not square to the centreline: normal y %.6f" % n.y)
    return adsk.core.Point3D.create(o.x - (0.1 * z_mm - o.z) * n.z / n.x, 0.1 * y_mm, 0.1 * z_mm)


def teardrop(ctx, sk, traces, near, up, y_name, dia):
    """A circle, and two tangents that meet at 90 degrees above it, up the
    face. near is the centre and up the way up, both in the sketch; traces are
    the transom's foot and the centreline."""
    foot, middle = traces
    pt, gc, sd = adsk.core.Point3D.create, sk.geometricConstraints, sk.sketchDimensions
    circle = sk.sketchCurves.sketchCircles.addByCenterRadius(pt(near.x + 0.013, near.y + 0.019, 0), ctx.val(dia) / 2)
    text = pt(near.x + 0.6, near.y + 0.4, 0)
    # a dimension has no sign: which side of the centreline is near's to say
    for line, expr in ((foot, HOLE_UP), (middle, "abs( %s )" % y_name)):
        sd.addOffsetDimension(line, circle.centerSketchPoint, text).parameter.expression = expr
    sd.addDiameterDimension(circle, text).parameter.expression = dia

    c, r = circle.centerSketchPoint.geometry, ctx.val(dia) / 2
    lines, reach = sk.sketchCurves.sketchLines, r * math.sqrt(2)
    axis = lines.addByTwoPoints(circle.centerSketchPoint, pt(c.x + reach * up[0], c.y + reach * up[1], 0))
    axis.isConstruction = True
    gc.addParallel(axis, middle)
    sd.addDistanceDimension(axis.startSketchPoint, axis.endSketchPoint, ctx.dims_or.AlignedDimensionOrientation,
                            text).parameter.expression = "%s / 2 * sqrt( 2 )" % dia
    for side in (1, -1):
        adsk.doEvents()
        k = r / math.sqrt(2)
        tip = pt(c.x + k * (up[0] - side * up[1]), c.y + k * (up[1] + side * up[0]), 0)
        line = lines.addByTwoPoints(axis.endSketchPoint, tip)
        gc.addCoincident(line.endSketchPoint, circle)
        gc.addTangent(line, circle)


def transom_holes(ctx, body):
    """The gland's hole and the dial's, square through the transom's wall."""
    face = transom_face(body)
    sk = ctx.root.sketches.addWithoutEdges(face)
    sk.name = "transom_holes"
    low = min(e.boundingBox.maxPoint.z for e in face.edges)
    feet = [e for e in face.edges if e.boundingBox.maxPoint.z < low + 1e-5]
    if len(feet) != 1:
        raise RuntimeError("the transom has %d lower edges, want 1" % len(feet))
    traces = []
    for source in (feet[0], ctx.root.xZConstructionPlane):
        adsk.doEvents()
        made = [adsk.fusion.SketchLine.cast(e) for e in sk.project2([source], True)]
        if len(made) != 1 or not made[0]:
            raise RuntimeError("transom_holes: a reference left %d traces, want one line" % len(made))
        made[0].isConstruction = True
        traces.append(made[0])
    for _name, y, z, y_name, dia in HOLES:
        near, above = [sk.modelToSketchSpace(on_transom(face, y, h)) for h in (z, z + 10)]
        size = math.hypot(above.x - near.x, above.y - near.y)
        up = ((above.x - near.x) / size, (above.y - near.y) / size)
        teardrop(ctx, sk, traces, near, up, y_name, dia)
    if not sk.isFullyConstrained:
        raise RuntimeError("transom_holes not fully constrained")

    # through the wall and 1 mm on, into the open behind it
    out = face_samples(face)[0][1]
    sketch_n = sk.xDirection.crossProduct(sk.yDirection)
    dirs = ctx.dirs
    inward = dirs.NegativeExtentDirection if sketch_n.dotProduct(out) > 0 else dirs.PositiveExtentDirection
    before = fine_mm3(body)
    inp = ctx.extrudes.createInput(ctx.all_profiles(sk), ctx.ops.CutFeatureOperation)
    inp.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(ctx.cbs("hull_wall + 1 mm")), inward)
    inp.participantBodies = [body]
    feature_ok(ctx, ctx.extrudes.add(inp), "transom_holes_cut")
    # the wall's own volume and no more, so nothing behind it was cut
    expect_close("transom_holes", before - fine_mm3(body), EXPECT["transom_holes_mm3"], 0.002)


def axis_meets(face, cylinder):
    """Where a cylinder's axis crosses a flat face's plane: (y, z) in mm."""
    o, n, a, p = face.geometry.origin, face.geometry.normal, cylinder.axis, cylinder.origin
    t = ((o.x - p.x) * n.x + (o.y - p.y) * n.y + (o.z - p.z) * n.z) / a.dotProduct(n)
    return round(10 * (p.y + t * a.y), 3), round(10 * (p.z + t * a.z), 3)


def measure_transom_holes(ctx, body):
    """Each hole's centre on the outer face and its width, from the model:
    {name: [y, z, width]} in mm. Its wall must be open at the centre and just
    under the point, and solid 2 mm outside the rim all round."""
    face = transom_face(body)
    out = face_samples(face)[0][1]
    ux, uz = out.z, -out.x                                 # up the face
    outside = adsk.fusion.PointContainment.PointOutsidePointContainment
    wall, found = 10 * ctx.val("hull_wall"), {}

    def spot(y, z, across, up, deep):
        """In mm: from a centre on the outer face, across to port, up the
        face, and in through the wall."""
        at = on_transom(face, y, z)
        return (10 * at.x + up * ux - deep * out.x, y + across, z + up * uz - deep * out.z)

    def is_open(p):
        return body.pointContainment(adsk.core.Point3D.create(*[0.1 * v for v in p])) == outside

    for name, y, z, _yn, dia in HOLES:
        r = 5 * ctx.val(dia)
        seen = sorted(set(axis_meets(face, f.geometry) for f in body.faces
                          if isinstance(f.geometry, adsk.core.Cylinder) and abs(10 * f.geometry.radius - r) < 1e-3
                          and abs(abs(f.geometry.axis.dotProduct(out)) - 1) < 1e-6))
        if len(seen) != 1:
            raise RuntimeError("%s: found %d round holes in the transom, want 1: %s" % (name, len(seen), seen))
        cy, cz = seen[0]
        port, stbd = [wall_along(body, spot(cy, cz, 0, 0, wall / 2), (0, side, 0))[0] for side in (1, -1)]
        got = [cy, cz, round(port + stbd, 3)]
        expect_each("transom_hole_%s" % name, got, [y, z, 2 * r], 0.1)
        if abs(port - stbd) > 0.05:
            raise RuntimeError("%s: the hole is not centred: %.3f mm to port, %.3f to starboard" % (name, port, stbd))
        tip = r * math.sqrt(2)
        for deep in (0.1, wall / 2, wall - 0.1):
            shut = [p for p in ((0, 0), (0, tip - 0.2), (0, 0.2 - r)) if not is_open(spot(cy, cz, p[0], p[1], deep))]
            leak = [p for p in ((r + 2, 0), (-r - 2, 0), (0, -r - 2), (0, tip + 2))
                    if is_open(spot(cy, cz, p[0], p[1], deep))]
            if shut or leak:
                raise RuntimeError("%s, %.1f mm in: closed at %s, open at %s" % (name, deep, shut, leak))
        found[name] = got
    return found


def cut_at_waterline(ctx, body, uprights):
    """Two bodies, below and above wl. A post or a pillar cut there would
    leave its top loose, or on the topsides where it stands against the side
    or on the stem's slope. So the uprights are taken out first, with the
    bodies kept for that, and then joined whole to the part below."""
    root = ctx.root
    wl_cm = ctx.val("wl")
    whole, whole_coarse = fine_mm3(body), mm3(body)
    combine(ctx, body, uprights, ctx.ops.CutFeatureOperation, True, "uprights_out")
    kept = [b.name for b in uprights]
    plane = ctx.plane_at_z("wl", "waterline")
    inp = root.features.splitBodyFeatures.createInput(body, plane, True)
    feature_ok(ctx, root.features.splitBodyFeatures.add(inp), "waterline_cut")
    cut = [b for b in root.bRepBodies if b.name not in kept]
    under = [b for b in cut if b.boundingBox.minPoint.z < wl_cm - 1e-3]
    if len(cut) != 2 or len(under) != 1:
        raise RuntimeError("the waterline left %d bodies, %d of them below it, want 2 and 1" % (len(cut), len(under)))
    combine(ctx, under[0], uprights, ctx.ops.JoinFeatureOperation, False, "uprights_whole")
    if root.bRepBodies.count != 2:
        raise RuntimeError("expected 2 bodies, found %d" % root.bRepBodies.count)

    pieces = {}
    for b in root.bRepBodies:
        low = b.boundingBox.minPoint.z < wl_cm - 1e-3
        b.name = "hull_under" if low else "hull_topsides"
        pieces[b.name] = b
    print("FH hull_pieces, default accuracy: %.2f, whole %.2f (fine %.2f)"
          % (sum(mm3(b) for b in pieces.values()), whole_coarse, whole))
    expect_close("hull_pieces", sum(fine_mm3(b) for b in pieces.values()), whole, 1e-4)
    white = appearance(ctx, *WHITE)
    if white:
        for b in pieces.values():
            b.appearance = white
    return pieces


def run(_context: str):
    app = adsk.core.Application.get()
    ctx = BuildCtx(app)
    root = ctx.root
    add_params(ctx, PARAMS)
    body = outer_solid(ctx)
    chamfer(ctx, body)
    posts = upright_blanks(ctx, body, "deck_post", "post_d", "hull_h - lid_t", POSTS)
    pillars = upright_blanks(ctx, body, "ctrl_pillar", "ctrl_boss_d", "ctrl_z", BOSSES)
    uprights = posts + pillars
    shell(ctx, body)
    trim_feet(ctx, body, uprights)
    deck_posts(ctx, body, posts)
    ctrl_pillars(ctx, body, pillars)
    transom_holes(ctx, body)

    # ---- whole-part checks, on the one body ------------------------------
    # beside it stand only the uprights kept for the waterline cut
    others = root.bRepBodies.count - len(uprights)
    if others != 1 or body.lumps.count != 1:
        raise RuntimeError("expected 1 body in one piece, found %d" % others)
    size = expect_bbox(NAME, body, EXPECT["bbox_mm"])
    bed = [f for f in body.faces if f.boundingBox.maxPoint.z < 1e-5]
    if abs(body.boundingBox.minPoint.z) > 1e-4 or len(bed) != 1:
        raise RuntimeError("the hull does not lie on the bed: min z %.4f mm, %d faces at 0"
                           % (10 * body.boundingBox.minPoint.z, len(bed)))
    lid_z = 10 * ev_cm(ctx, "hull_h - lid_t")
    cavity = [wall_along(body, (x, 0.0, lid_z), (0, 1, 0))[0] for x in CAVITY_X]
    expect_each("cavity_42_mm", cavity, EXPECT["cavity_42_mm"], WALL_TOL_MM)
    bow = PROFILE.index(max(PROFILE))
    ends = [end_wall(body, PROFILE[0], PROFILE[-1]), end_wall(body, PROFILE[bow - 1], PROFILE[bow])]
    expect_each("end_wall_mm", ends, EXPECT["end_wall_mm"], WALL_TOL_MM)
    low = downward_faces(body, 0.1, size[2] + 1, 60, 12)
    if low:
        raise RuntimeError("hull overhangs past 45 degrees: %s" % low[:6])
    holes = measure_transom_holes(ctx, body)
    bosses = bores_mm(ctx, "ctrl_pilot_d")
    if [b[:2] for b in bosses] != sorted((round(x, 4), round(y, 4)) for x, y, _xn, _yn in BOSSES):
        raise RuntimeError("the board's pilot holes are at %s" % bosses)
    tops = [top for _x, _y, top in bosses]
    expect_each("ctrl_boss_top_mm", tops, [10 * ctx.val("ctrl_z")] * len(BOSSES), 0.01)
    expect_healthy(ctx)
    total, faces = fine_mm3(body), body.faces.count

    # ---- the waterline ---------------------------------------------------
    pieces = cut_at_waterline(ctx, body, uprights)
    expect_healthy(ctx)
    pieces_mm3 = dict((n, round(fine_mm3(b), 1)) for n, b in pieces.items())
    # This also rebuilds both bodies, which the liveness sweep needs (see
    # fine_mm3). No fine_mm3 after this line.
    prove_posts(ctx, "deck_bore_d")
    prove_symmetric(ctx, "ctrl_y", lambda: [y for _x, y, _top in bores_mm(ctx, "ctrl_pilot_d")])
    report(NAME, bbox_mm=[round(v, 2) for v in size], volume_mm3=round(total, 1), faces=faces,
           mass_g=round(total * 1.27e-3, 1), bodies=len(pieces),
           pieces_mm3=pieces_mm3,
           cavity_42_mm=[round(v, 3) for v in cavity], end_wall_mm=[round(v, 3) for v in ends],
           downward_faces=len(low), transom_holes_mm=holes, ctrl_boss_top_mm=tops)
