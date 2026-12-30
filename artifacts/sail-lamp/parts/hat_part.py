

# ---- the hat -------------------------------------------------------------
# The whole sail as one thin shell, standing as it prints: X along the sail,
# Y through its depth (0 at mid-depth), Z up from the skirt's bottom edge on
# the bed. The outline is fixed art from sail_geom.outline_pts: one fitted
# spline up one side, over the cap and down the other, so each face has a
# single smooth edge to round. Change the curve in spec.json and regenerate.
#
# The shell is then cut at every colour change (BANDS, fixed art like the
# outline), so each dark band and each lit stretch is a body of its own:
# band_01, sail_01, band_02 ... from the bed up. The stripes show in Fusion
# and reach the slicer as parts, one filament each.

BLACK = ("Fusion Appearance Library", "Plastic - Matte (Black)", "sail_lamp_black")
CLEAR = ("Fusion Appearance Library", "Polycarbonate (Clear)", "sail_lamp_clear")


def split_bands(ctx, body, total_mm3):
    """Cut the one shell at every colour change and name the pieces. Returns
    [(name, kind, z0, z1, mm3)] from the bed up. total_mm3 is the whole shell's
    fine_mm3: by the default integration the uncut shell reads 0.02% low, more
    than the check on the pieces allows."""
    root = ctx.root
    upper = body
    for k, (z0, _z1, _kind) in enumerate(BANDS[1:], start=1):
        plane = ctx.plane_at_z("%s mm" % z0, "band_cut_%02d" % k)
        inp = root.features.splitBodyFeatures.createInput(upper, plane, True)
        f = root.features.splitBodyFeatures.add(inp)
        f.name = "band_split_%02d" % k
        if f.healthState not in HEALTHY:
            raise RuntimeError("%s unhealthy: %s" % (f.name, f.errorOrWarningMessage))
        upper = None
        for b in f.bodies:
            if 10 * b.boundingBox.minPoint.z > z0 - 0.01:
                upper = b
        if upper is None:
            raise RuntimeError("%s left nothing above %.2f mm" % (f.name, z0))
        adsk.doEvents()
    if root.bRepBodies.count != len(BANDS):
        raise RuntimeError("expected %d bodies after the cuts, found %d"
                           % (len(BANDS), root.bRepBodies.count))
    paint = {"dark": appearance(ctx, *BLACK), "lit": appearance(ctx, *CLEAR)}
    count = {"dark": 0, "lit": 0}
    pieces = []
    for z0, z1, kind in BANDS:
        mine = [b for b in root.bRepBodies if abs(10 * b.boundingBox.minPoint.z - z0) < 0.05]
        if len(mine) != 1:
            raise RuntimeError("%d bodies start at %.2f mm, want 1" % (len(mine), z0))
        b = mine[0]
        if abs(10 * b.boundingBox.maxPoint.z - z1) > 0.05:
            raise RuntimeError("the body from %.2f mm ends at %.3f mm, want %.2f"
                               % (z0, 10 * b.boundingBox.maxPoint.z, z1))
        count[kind] += 1
        b.name = "%s_%02d" % ("band" if kind == "dark" else "sail", count[kind])
        if paint[kind]:
            b.appearance = paint[kind]
        pieces.append((b.name, kind, z0, z1, fine_mm3(b)))
        adsk.doEvents()
    expect_close("hat_pieces", sum(p[4] for p in pieces), total_mm3, 1e-4)
    return pieces


def prove_skin(ctx):
    """Step the skin, see every piece change with it, put it back. The sweep
    tests the skin as well; this is here because it also rebuilds every piece,
    which the sweep needs after the last fine_mm3 (see there)."""
    def volumes():
        return dict((b.name, mm3(b)) for b in ctx.root.bRepBodies)

    before = volumes()
    p = ctx.up.itemByName("skin")
    was = p.expression
    p.expression = "( %s ) + 0.1 mm" % was  # fusionhelper: allow R5 — nothing held is used again; volumes looks the bodies up afresh
    adsk.doEvents()
    stepped = volumes()
    p.expression = was  # fusionhelper: allow R5 — restores the value; the bodies are looked up afresh after it
    adsk.doEvents()
    restored = volumes()
    if len(before) != len(BANDS) or set(stepped) != set(before) or set(restored) != set(before):
        raise RuntimeError("skin: the pieces changed name or number: %s, stepped %s, restored %s"
                           % (sorted(before), sorted(stepped), sorted(restored)))
    still = [n for n in before if stepped[n] < 1.05 * before[n]]
    if still:
        raise RuntimeError("skin does not thicken %s" % still)
    off = [n for n in before if abs(restored[n] - before[n]) > 1e-6 * before[n]]
    if off:
        raise RuntimeError("skin: these pieces did not come back: %s" % off)
    expect_healthy(ctx)
    print("FH skin live: %d pieces, %.2f mm3, stepped 0.1 mm to %.2f, back to %.2f"
          % (len(before), sum(before.values()), sum(stepped.values()), sum(restored.values())))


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
    total, faces = fine_mm3(body), body.faces.count

    # ---- the bands: cut the shell into its colours -----------------------
    pieces = split_bands(ctx, body, total)
    expect_healthy(ctx)
    black = sum(p[4] for p in pieces if p[1] == "dark")
    # This also rebuilds every piece, which the liveness sweep needs (see
    # fine_mm3). No fine_mm3 after this line.
    prove_skin(ctx)
    report(NAME, bbox_mm=[round(v, 2) for v in size], volume_mm3=round(total, 1),
           faces=faces, mass_g=round(total * 1.27e-3, 1),
           bodies=len(pieces), black_mm3=round(black, 1), clear_mm3=round(total - black, 1),
           overhang_from_mm=min([z for _n, z in high]) if high else None)
