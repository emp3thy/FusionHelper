

# ---- the hat -------------------------------------------------------------
# The whole sail as one thin shell, standing as it prints: X along the sail,
# Y through its depth (0 at mid-depth), Z up from the skirt's bottom edge on
# the bed. The outline is fixed art from sail_geom.outline_pts: one fitted
# spline up one side, over the cap and down the other, so each face has a
# single smooth edge to round. Change the curve in spec.json and regenerate.

def run(_context: str):
    app = adsk.core.Application.get()
    ctx = BuildCtx(app)
    root = ctx.root
    add_params(ctx, PARAMS)
    half_cm = ctx.val("hat_d") / 2

    # ---- outline: one spline and the bottom line -------------------------
    sk = root.sketches.add(root.xZConstructionPlane)
    sk.name = "hat_outline"
    foot_u, foot_z = OUTLINE[-1]
    right = [(foot_u, 0.0), (foot_u, foot_z / 2)] + [OUTLINE[k] for k in range(len(OUTLINE) - 1, -1, -1)]
    cap_u, cap_z = OUTLINE[0]
    cap = [(cap_u / 2, cap_z), (0.0, cap_z), (-cap_u / 2, cap_z)]
    left = [(-u, z) for u, z in OUTLINE] + [(-foot_u, foot_z / 2), (-foot_u, 0.0)]
    fit = adsk.core.ObjectCollection.create()
    for u, z in right + cap + left:  # fusionhelper: allow R11 — collection add, not a document mutation
        fit.add(sk.modelToSketchSpace(adsk.core.Point3D.create(u * 0.1, 0, z * 0.1)))
    spline = sk.sketchCurves.sketchFittedSplines.add(fit)
    sk.sketchCurves.sketchLines.addByTwoPoints(spline.endSketchPoint, spline.startSketchPoint)
    fix_all(sk)
    if sk.profiles.count != 1:
        raise RuntimeError("hat_outline has %d profiles, want 1" % sk.profiles.count)

    # ---- solid, hat_d thick about mid-depth ------------------------------
    inp = ctx.extrudes.createInput(ctx.all_profiles(sk), ctx.ops.NewBodyFeatureOperation)
    inp.setSymmetricExtent(ctx.cbs("hat_d"), True)
    f = ctx.extrudes.add(inp)
    f.name = "hat_solid"
    body = f.bodies.item(0)

    # ---- round both faces' edges, the bottom edge left square ------------
    edges = adsk.core.ObjectCollection.create()
    for e in body.edges:  # fusionhelper: allow R11 — collection add, not a document mutation
        a, b = e.startVertex.geometry, e.endVertex.geometry
        on_face = abs(abs(a.y) - half_cm) < 1e-5 and abs(a.y - b.y) < 1e-5
        if on_face and e.boundingBox.maxPoint.z > 1e-3:
            edges.add(e)
    if edges.count < 2:
        raise RuntimeError("found %d face edges to round, want at least 2" % edges.count)
    fi = root.features.filletFeatures.createInput()
    fi.edgeSetInputs.addConstantRadiusEdgeSet(edges, ctx.cbs("edge_r"), False)
    fillet = root.features.filletFeatures.add(fi)
    fillet.name = "hat_edge_round"
    if fillet.healthState not in HEALTHY:
        raise RuntimeError("hat_edge_round unhealthy: %s" % fillet.errorOrWarningMessage)
    expect_healthy(ctx)
    expect_close("hat_solid", mm3(body), EXPECT["hat_solid_mm3"], 0.01)

    # ---- hollow it, open at the bottom -----------------------------------
    bottom = None
    for face in body.faces:
        if isinstance(face.geometry, adsk.core.Plane) and face.boundingBox.maxPoint.z < 1e-4:
            bottom = face
    if bottom is None:
        raise RuntimeError("bottom face not found")
    faces = adsk.core.ObjectCollection.create()
    faces.add(bottom)
    si = root.features.shellFeatures.createInput(faces, False)
    si.insideThickness = ctx.cbs("skin")
    shell = root.features.shellFeatures.add(si)
    shell.name = "hat_shell"
    if shell.healthState not in HEALTHY:
        raise RuntimeError("hat_shell unhealthy: %s" % shell.errorOrWarningMessage)
    expect_close("hat_shell", mm3(body), EXPECT["hat_shell_mm3"], 0.05)

    # ---- a test slice keeps only what is below slice_z -------------------
    if SLICED:
        top = ctx.plane_at_z("slice_z", "slice_top")
        # sized from live parameters so nothing in the sketch is a bare number:
        # 20 x hat_d each way along the sail, hat_d each way through it
        sk = rect_sketch(ctx, top, "hat_slice", ctx.val("slice_z"),
                         (("0 mm", "hat_d * 20", "0 mm", "hat_d"),))
        f = ctx.blind_cut(ctx.all_profiles(sk), "slice_z * 5", [body], "slice")
        f.name = "hat_slice_cut"

    # ---- whole-part checks ----------------------------------------------
    if root.bRepBodies.count != 1:
        raise RuntimeError("expected 1 body, found %d" % root.bRepBodies.count)
    body.name = NAME
    size = expect_bbox(NAME, body, EXPECT["bbox_mm"])
    if abs(body.boundingBox.minPoint.z) > 1e-4:
        raise RuntimeError("hat does not stand on the bed: min z %.3f mm"
                           % (10 * body.boundingBox.minPoint.z))
    low = downward_faces(body, 0.1, EXPECT["no_overhang_below_mm"], 60, 12)
    if low:
        raise RuntimeError("hat overhangs past 45 degrees below %.1f mm: %s"
                           % (EXPECT["no_overhang_below_mm"], low[:6]))
    high = downward_faces(body, EXPECT["no_overhang_below_mm"], 10 * body.boundingBox.maxPoint.z + 1, 240, 12)
    expect_healthy(ctx)
    report(NAME, bbox_mm=[round(v, 2) for v in size], volume_mm3=round(mm3(body), 1),
           faces=body.faces.count, mass_g=round(mm3(body) * 1.27e-3, 1),
           overhang_from_mm=min([z for _n, z in high]) if high else None)
