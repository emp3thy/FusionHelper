

# ---- the hull ------------------------------------------------------------
# The yacht hull as it prints: flat bottom on the bed, X from the stern (0)
# to the bow, Y to port, open at the top.
#
# The outline on the bed (BOTTOM) and the side view (PROFILE) are fixed art
# from hull_geom. The outline is extruded up with the sides leaning out, the
# side view keeps what lies inside it, then the solid is chamfered, shelled
# and given its deck posts. Last it is cut at the waterline into two bodies,
# hull_under and hull_topsides. The posts stand on the floor, so they belong
# to hull_under all the way up.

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
    """The side view: straight lines round the ends and the bottom, and the
    sheer as one spline, so the hull's top is one face."""
    sk = ctx.root.sketches.add(ctx.root.xZConstructionPlane)
    sk.name = "hull_profile"
    bow = PROFILE.index(max(PROFILE))
    sheer = art_spline(sk, [(x, 0.0, z) for x, z in PROFILE[bow:]])
    lines = sk.sketchCurves.sketchLines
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


def chamfer_and_shell(ctx, body):
    # only along the sides: the counter and the stem already rise at 45
    # degrees, and a chamfer at their feet would be flatter than that
    before = mm3(body)
    run = sum(10 * bottom_side_edge(body, side).length for side in (1, -1))
    c, lean = 10 * ctx.val("bilge_c"), ctx.val("side_lean")
    chamfer_side(ctx, body, 1, "bilge_port")
    chamfer_side(ctx, body, -1, "bilge_starboard")
    expect_close("hull_bilge", before - mm3(body), run * c * c * (1 - math.tan(lean)) / 2, 0.05)

    faces = adsk.core.ObjectCollection.create()
    faces.add(sheer_face(ctx, body))
    si = ctx.root.features.shellFeatures.createInput(faces, False)
    si.insideThickness = ctx.cbs("hull_wall")
    feature_ok(ctx, ctx.root.features.shellFeatures.add(si), "hull_shell")
    enter, leave = wall_along(body, (CAVITY_X[1], 0.0, 20.0), (0, 0, -1))
    expect_each("hull_floor", [leave - enter, leave], [10 * ctx.val("hull_wall"), 20.0], 0.01)


def deck_posts(ctx, body):
    bed = ctx.root.xYConstructionPlane
    before = mm3(body)
    sk = circles(ctx, bed, "0 mm", "post_d", "deck_posts", POSTS)
    tapered(ctx, sk, "hull_h - lid_t", "0 deg", ctx.ops.JoinFeatureOperation, [body], "deck_posts_join")
    expect_close("hull_posts", mm3(body) - before, EXPECT["posts_mm3"], 0.002)

    before = mm3(body)
    cut = ctx.ops.CutFeatureOperation
    sk = circles(ctx, bed, "0 mm", "deck_bore_d", "deck_bores", POSTS)
    tapered(ctx, sk, "deck_bore_h", "0 deg", cut, [body], "deck_bores_cut")
    shoulder = ctx.plane_at_z("deck_bore_h", "bore_shoulder")
    sk = circles(ctx, shoulder, "deck_bore_h", "deck_bore_d", "bore_cones", POSTS)
    tapered(ctx, sk, "( deck_bore_d - deck_clear_d ) / 2", "-45 deg", cut, [body], "bore_cones_cut")
    sk = circles(ctx, bed, "0 mm", "deck_clear_d", "bolt_holes", POSTS)
    tapered(ctx, sk, "hull_h - lid_t + 1 mm", "0 deg", cut, [body], "bolt_holes_cut")
    expect_close("hull_bores", before - mm3(body), EXPECT["bores_mm3"], 0.002)


def cut_at_waterline(ctx, body):
    """Two bodies, below and above wl. The cut leaves the tops of the posts
    loose above it; they are joined back on to the posts below."""
    root = ctx.root
    wl_cm = ctx.val("wl")
    whole, whole_coarse = fine_mm3(body), mm3(body)
    plane = ctx.plane_at_z("wl", "waterline")
    inp = root.features.splitBodyFeatures.createInput(body, plane, True)
    feature_ok(ctx, root.features.splitBodyFeatures.add(inp), "waterline_cut")
    under = [b for b in root.bRepBodies if b.boundingBox.minPoint.z < wl_cm - 1e-3]
    above = [b for b in root.bRepBodies if b.boundingBox.minPoint.z >= wl_cm - 1e-3]
    tops = [b for b in above if b.boundingBox.maxPoint.x - b.boundingBox.minPoint.x < 2 * ctx.val("post_d")]
    sides = [b for b in above if b.boundingBox.maxPoint.x - b.boundingBox.minPoint.x > 20]
    if len(under) != 1 or len(sides) != 1 or len(tops) != len(POSTS):
        raise RuntimeError("the waterline left %d bodies below, %d sides and %d post tops, want 1, 1 and %d"
                           % (len(under), len(sides), len(tops), len(POSTS)))
    tools = adsk.core.ObjectCollection.create()
    for b in tops:  # fusionhelper: allow R11 — collection add, not a document mutation
        tools.add(b)
    ci = root.features.combineFeatures.createInput(under[0], tools)
    ci.operation = ctx.ops.JoinFeatureOperation  # pyright: ignore[reportAttributeAccessIssue]  -- enum setter, a known stub gap
    feature_ok(ctx, root.features.combineFeatures.add(ci), "posts_whole")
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
    chamfer_and_shell(ctx, body)
    deck_posts(ctx, body)

    # ---- whole-part checks, on the one body ------------------------------
    if root.bRepBodies.count != 1 or body.lumps.count != 1:
        raise RuntimeError("expected 1 body in one piece, found %d" % root.bRepBodies.count)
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
    expect_healthy(ctx)
    total, faces = fine_mm3(body), body.faces.count

    # ---- the waterline ---------------------------------------------------
    pieces = cut_at_waterline(ctx, body)
    expect_healthy(ctx)
    pieces_mm3 = dict((n, round(fine_mm3(b), 1)) for n, b in pieces.items())
    # This also rebuilds both bodies, which the liveness sweep needs (see
    # fine_mm3). No fine_mm3 after this line.
    prove_symmetric(ctx, "post_y", lambda: [y for _x, y, _top in bores_mm(ctx, "deck_bore_d")])
    report(NAME, bbox_mm=[round(v, 2) for v in size], volume_mm3=round(total, 1), faces=faces,
           mass_g=round(total * 1.27e-3, 1), bodies=len(pieces),
           pieces_mm3=pieces_mm3,
           cavity_42_mm=[round(v, 3) for v in cavity], end_wall_mm=[round(v, 3) for v in ends],
           downward_faces=len(low))
