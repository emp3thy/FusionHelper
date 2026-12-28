

# ---- the boom ------------------------------------------------------------
# The dark bar the sail stands on, as it prints: underside on the bed, X
# along the sail, Y through its depth, origin at the centre of the underside.
# The hat's skirt drops into the groove; the frame's tenon passes through the
# slot; two bolts come up into the pilot holes from under the deck.
#
# The groove is placed from the boom's own size (end_lip, side_lip), so a
# longer or wider boom carries its groove with it.

def upright_edges(body, half_x_cm, half_y_cm):
    """The four vertical edges at (+/-half_x, +/-half_y), found by where
    they are."""
    found = adsk.core.ObjectCollection.create()
    for e in body.edges:  # fusionhelper: allow R11 — collection add, not a document mutation
        if not isinstance(e.geometry, adsk.core.Line3D):
            continue
        a, b = e.startVertex.geometry, e.endVertex.geometry
        if abs(a.x - b.x) > 1e-6 or abs(a.y - b.y) > 1e-6 or abs(a.z - b.z) < 1e-6:
            continue
        if abs(abs(a.x) - half_x_cm) < 1e-4 and abs(abs(a.y) - half_y_cm) < 1e-4:
            found.add(e)
    if found.count != 4:
        raise RuntimeError("found %d upright edges at %.3f, %.3f mm, want 4"
                           % (found.count, 10 * half_x_cm, 10 * half_y_cm))
    return found


def round_uprights(ctx, body, half_x, half_y, radius, name):
    edges = upright_edges(body, ev_cm(ctx, half_x), ev_cm(ctx, half_y))
    fi = ctx.root.features.filletFeatures.createInput()
    fi.edgeSetInputs.addConstantRadiusEdgeSet(edges, ctx.cbs(radius), False)
    f = ctx.root.features.filletFeatures.add(fi)
    f.name = name
    if f.healthState not in HEALTHY:
        raise RuntimeError("%s unhealthy: %s" % (name, f.errorOrWarningMessage))
    expect_healthy(ctx)


def pilot_bores_mm(ctx):
    """Where the two pilot bores are along the sail, read from the body as
    it stands now (the body is looked up afresh on every call)."""
    body = ctx.root.bRepBodies.itemByName(NAME)
    r_cm = ctx.val("pilot_d") / 2
    return sorted(set(round(face.geometry.origin.x * 10, 3) for face in body.faces
                      if isinstance(face.geometry, adsk.core.Cylinder)
                      and abs(face.geometry.radius - r_cm) < 1e-5
                      and abs(abs(face.geometry.axis.z) - 1) < 1e-6))


def run(_context: str):
    app = adsk.core.Application.get()
    ctx = BuildCtx(app)
    root = ctx.root
    add_params(ctx, PARAMS)
    height_cm = ctx.val("boom_h")

    def on_bed(b):
        bb = b.boundingBox
        return bb.minPoint.z > -1e-4 and abs(bb.maxPoint.z - height_cm) < 1e-4

    # ---- the bar, ends rounded -------------------------------------------
    sk = rect_sketch(ctx, root.xYConstructionPlane, "boom_bar", 0.0,
                     (("0 mm", "boom_l / 2", "0 mm", "boom_w / 2"),))
    f, body = ctx.checked_newbody(ctx.all_profiles(sk), "boom_h", on_bed, "boom_up")
    f.name = "boom_bar_extrude"
    block = mm3(body)
    round_uprights(ctx, body, "boom_l / 2", "boom_w / 2", "boom_r", "boom_end_round")
    expect_close("boom_ends", block - mm3(body), EXPECT["boom_ends_mm3"], 0.002)

    # ---- the groove: a pocket, then an island stood back up in it --------
    before = mm3(body)
    top = ctx.plane_at_z("boom_h", "boom_top")
    sk = rect_sketch(ctx, top, "boom_pocket", height_cm, (POCKET,))
    f = ctx.blind_cut(ctx.all_profiles(sk), "groove_d", [body], "boom_down")
    f.name = "boom_pocket_cut"
    round_uprights(ctx, body, POCKET[1], POCKET[3], "edge_r + groove_c", "boom_pocket_round")
    floor = ctx.plane_at_z("boom_h - groove_d", "groove_floor")
    sk = rect_sketch(ctx, floor, "boom_island", ev_cm(ctx, "boom_h - groove_d"), (ISLAND,))
    pocketed = body.volume

    def stood_up(b):
        return b.volume > pocketed + 1e-6 and on_bed(b)

    f = ctx.checked_join(ctx.all_profiles(sk), "groove_d", body, stood_up, "boom_up")
    f.name = "boom_island_join"
    round_uprights(ctx, body, ISLAND[1], ISLAND[3], "edge_r - skin - groove_c", "boom_island_round")
    expect_close("boom_groove", before - mm3(body), EXPECT["boom_groove_mm3"], 0.002)

    # ---- the tenon slot, right through -----------------------------------
    before = mm3(body)
    sk = rect_sketch(ctx, top, "boom_slot", height_cm, (SLOT,))
    f = ctx.blind_cut(ctx.all_profiles(sk), "boom_h", [body], "boom_down")
    f.name = "boom_slot_cut"
    expect_close("boom_slot", before - mm3(body), EXPECT["boom_slot_mm3"], 0.002)

    # ---- two pilot holes up from the underside ---------------------------
    before = mm3(body)
    sk = root.sketches.add(root.xYConstructionPlane)
    sk.name = "boom_pilots"
    o = sk.modelToSketchSpace(adsk.core.Point3D.create(0, 0, 0))
    px = sk.modelToSketchSpace(adsk.core.Point3D.create(1, 0, 0))
    along_h = abs(px.x - o.x) >= abs(px.y - o.y)      # is model X the sketch's horizontal?
    off_cm, r_cm = ctx.val("bolt_off"), ctx.val("pilot_d") / 2
    gc = sk.geometricConstraints
    orient = (ctx.dims_or.HorizontalDimensionOrientation if along_h
              else ctx.dims_or.VerticalDimensionOrientation)
    circles = []
    for k, side in enumerate((-1, 1)):
        adsk.doEvents()
        near = sk.modelToSketchSpace(adsk.core.Point3D.create(
            side * off_cm + 0.013 + 0.004 * k, 0.019 + 0.006 * k, 0))
        circle = sk.sketchCurves.sketchCircles.addByCenterRadius(near, r_cm)
        if along_h:
            gc.addHorizontalPoints(sk.originPoint, circle.centerSketchPoint)
        else:
            gc.addVerticalPoints(sk.originPoint, circle.centerSketchPoint)
        anchor = adsk.core.Point3D.create(near.x, near.y + 0.6, 0)
        d = sk.sketchDimensions.addDistanceDimension(
            sk.originPoint, circle.centerSketchPoint, orient, anchor)
        d.parameter.expression = "bolt_off"
        d = sk.sketchDimensions.addDiameterDimension(circle, anchor)
        d.parameter.expression = "pilot_d"
        circles.append((side, circle))
    if not sk.isFullyConstrained:
        raise RuntimeError("boom_pilots not fully constrained")
    for side, circle in circles:
        at = sk.sketchToModelSpace(circle.centerSketchPoint.geometry)
        if abs(at.x - side * off_cm) > 1e-4 or abs(at.y) > 1e-4:
            raise RuntimeError("pilot hole landed at %.3f, %.3f mm, want %.3f, 0"
                               % (10 * at.x, 10 * at.y, 10 * side * off_cm))
    f = ctx.blind_cut(ctx.all_profiles(sk), "pilot_l", [body], "boom_up",
                      min_vol_cm3=EXPECT["boom_pilot_mm3"] / 2000.0)
    f.name = "boom_pilot_cut"
    expect_close("boom_pilot", before - mm3(body), EXPECT["boom_pilot_mm3"], 0.02)

    # ---- whole-part checks ----------------------------------------------
    if root.bRepBodies.count != 1:
        raise RuntimeError("expected 1 body, found %d" % root.bRepBodies.count)
    body.name = NAME
    expect_close("boom", mm3(body), EXPECT["boom_mm3"], 0.002)
    size = expect_bbox(NAME, body, EXPECT["bbox_mm"])
    if abs(body.boundingBox.minPoint.z) > 1e-4:
        raise RuntimeError("boom does not lie on the bed")

    # measured, not computed: the long walls of slot, island, pocket and bar
    walls = sorted(set(round(abs(face.geometry.origin.y) * 10, 3) for face in body.faces
                       if isinstance(face.geometry, adsk.core.Plane)
                       and abs(abs(face.geometry.normal.y) - 1) < 1e-6))
    if len(walls) != 4:
        raise RuntimeError("expected 4 long wall positions, found %s" % walls)
    groove_w, slot_wall = walls[2] - walls[1], walls[1] - walls[0]
    if abs(groove_w - EXPECT["groove_w_mm"]) > 0.01:
        raise RuntimeError("groove is %.3f mm wide, want %.3f" % (groove_w, EXPECT["groove_w_mm"]))

    # nothing overhangs but the ceilings of the two pilot bores, which bridge
    low = []
    for face in body.faces:
        bb = face.boundingBox
        if (bb.maxPoint.x - bb.minPoint.x <= 2 * SMALL_BORE_CM + 1e-4
                and bb.maxPoint.y - bb.minPoint.y <= 2 * SMALL_BORE_CM + 1e-4):
            continue
        for at, nrm in face_samples(face):
            if at.z > 0.01 and nrm.z < OVERHANG_LIMIT:
                low.append((round(nrm.z, 3), round(at.z * 10, 2)))
    if low:
        raise RuntimeError("boom overhangs past 45 degrees: %s" % low[:6])
    expect_healthy(ctx)
    volume, faces = mm3(body), body.faces.count

    # bolt_off is live, but the liveness sweep cannot see it: the two holes
    # move apart symmetrically. Step it, read the bores back, put it back.
    off_mm = 10 * off_cm
    spacing = ctx.up.itemByName("bolt_off")
    was = spacing.expression
    spacing.expression = "( %s ) + 3 mm" % was  # fusionhelper: allow R5 — nothing held is used again; pilot_bores_mm looks the body up afresh
    adsk.doEvents()
    stepped = pilot_bores_mm(ctx)
    spacing.expression = was  # fusionhelper: allow R5 — restores the value; the body is looked up afresh after it
    adsk.doEvents()
    restored = pilot_bores_mm(ctx)
    if stepped != [round(-off_mm - 3, 3), round(off_mm + 3, 3)]:
        raise RuntimeError("bolt_off does not move the pilot holes: stepped to %s" % stepped)
    if restored != [round(-off_mm, 3), round(off_mm, 3)]:
        raise RuntimeError("pilot holes did not come back: %s" % restored)
    expect_healthy(ctx)
    print("FH bolt_off live: bores at %s, stepped 3 mm to %s" % (restored, stepped))
    report(NAME, bbox_mm=[round(v, 2) for v in size], volume_mm3=round(volume, 1),
           faces=faces, groove_w_mm=round(groove_w, 3),
           slot_wall_mm=round(slot_wall, 3), mass_g=round(volume * 1.27e-3, 1))
