

# ---- the frame -----------------------------------------------------------
# Mast, arms, foot rails and tenon as one body, built lying on its back: the
# closed side on the bed (z = 0), the open side up. The origin is the centre
# of the mast's top end; Y runs up the mast, so every part of the frame lies
# at negative Y and no rectangle has a corner on an origin axis (a distance
# dimension cannot be zero).

def run(_context: str):
    app = adsk.core.Application.get()
    ctx = BuildCtx(app)
    root = ctx.root
    add_params(ctx, PARAMS)
    depth_cm = ctx.val("frame_d")

    # ---- body: spine, then the arms of each side joined on ---------------
    sk = rect_sketch(ctx, root.xYConstructionPlane, "frame_spine", 0.0, SPINE_RECTS)

    def on_bed(b):
        bb = b.boundingBox
        return bb.minPoint.z > -1e-4 and abs(bb.maxPoint.z - depth_cm) < 1e-4

    f, body = ctx.checked_newbody(ctx.all_profiles(sk), "frame_d", on_bed, "frame_up")
    f.name = "frame_spine_extrude"
    for name, rects in (("frame_arms_a", ARMS_A_RECTS), ("frame_arms_b", ARMS_B_RECTS)):
        adsk.doEvents()
        sk = rect_sketch(ctx, root.xYConstructionPlane, name, 0.0, rects)
        before = body.volume

        def grew(b):
            return b.volume > before + 1e-6 and on_bed(b)

        f = ctx.checked_join(ctx.all_profiles(sk), "frame_d", body, grew, "frame_up")
        f.name = name + "_join"
    expect_close("frame_body", mm3(body), EXPECT["frame_body_mm3"], 0.002)

    # ---- wire channel and strip steps: one depth, from the open side. A
    # step stops at the mast's side, so the mast keeps its walls -----------
    open_side = ctx.plane_at_z("frame_d", "open_side")
    solid = mm3(body)
    for name, rects in (("frame_cut_spine", CUT_SPINE_RECTS),
                        ("frame_cut_a", CUT_A_RECTS), ("frame_cut_b", CUT_B_RECTS)):
        adsk.doEvents()
        sk = rect_sketch(ctx, open_side, name, depth_cm, rects)
        f = ctx.blind_cut(ctx.all_profiles(sk), "step_w", [body], "open_cut")
        f.name = name
    expect_close("frame_cut", solid - mm3(body), EXPECT["frame_cut_mm3"], 0.002)

    # ---- wire notches: shallow, through the mast wall from step to channel
    solid = mm3(body)
    for name, rects in (("frame_notch_a", NOTCH_A_RECTS), ("frame_notch_b", NOTCH_B_RECTS)):
        adsk.doEvents()
        sk = rect_sketch(ctx, open_side, name, depth_cm, rects)
        f = ctx.blind_cut(ctx.all_profiles(sk), "notch_w", [body], "open_cut")
        f.name = name
    expect_close("frame_notch", solid - mm3(body), EXPECT["frame_notch_mm3"], 0.002)

    # ---- wire runs: the return wire's groove along each strip arm, then the
    # wall between groove and seat at the tip. Their edges coincide, so
    # grooves and crossings are separate sketches --------------------------
    solid = mm3(body)
    for name, rects in (("frame_run_a", RUN_A_RECTS), ("frame_run_b", RUN_B_RECTS),
                        ("frame_cross_a", CROSS_A_RECTS), ("frame_cross_b", CROSS_B_RECTS)):
        adsk.doEvents()
        sk = rect_sketch(ctx, open_side, name, depth_cm, rects)
        f = ctx.blind_cut(ctx.all_profiles(sk), "run_d", [body], "open_cut")
        f.name = name
    expect_close("frame_run", solid - mm3(body), EXPECT["frame_run_mm3"], 0.002)

    # ---- pilot hole for the mast bolt, up from the tenon's foot ----------
    if PILOT is not None:
        foot_y = body.boundingBox.minPoint.y
        foot = None
        for face in body.faces:
            g = face.geometry
            if not isinstance(g, adsk.core.Plane) or abs(abs(g.normal.y) - 1) > 1e-6:
                continue
            fb = face.boundingBox
            if abs(fb.minPoint.y - foot_y) < 1e-5 and abs(fb.maxPoint.y - foot_y) < 1e-5:
                foot = face
        if foot is None:
            raise RuntimeError("tenon foot face not found")
        sk = root.sketches.addWithoutEdges(foot)
        sk.name = "frame_pilot"
        o = sk.sketchToModelSpace(adsk.core.Point3D.create(0, 0, 0))
        if abs(o.x) > 1e-5 or abs(o.z) > 1e-5:
            raise RuntimeError("pilot sketch origin is not under the model origin: %.4f %.4f"
                               % (o.x, o.z))
        want = (ev_cm(ctx, PILOT["u"]), foot_y, ev_cm(ctx, PILOT["z"]))
        circle = ctx.bound_circle(sk, want, ev_cm(ctx, PILOT["dia"]) / 2, PILOT["dia"],
                                  x_pos=PILOT["u"], v_pos=PILOT["z"])
        if not sk.isFullyConstrained:
            raise RuntimeError("frame_pilot not fully constrained")
        at = sk.sketchToModelSpace(circle.centerSketchPoint.geometry)
        if abs(at.x - want[0]) > 1e-4 or abs(at.z - want[2]) > 1e-4:
            raise RuntimeError("pilot hole landed at %.3f, %.3f mm, want %.3f, %.3f"
                               % (10 * at.x, 10 * at.z, 10 * want[0], 10 * want[2]))
        before_mm3 = mm3(body)
        f = ctx.blind_cut(ctx.all_profiles(sk), PILOT["depth"], [body], "pilot",
                          min_vol_cm3=EXPECT["pilot_mm3"] / 2000.0)
        f.name = "frame_pilot_cut"
        expect_close("frame_pilot", before_mm3 - mm3(body), EXPECT["pilot_mm3"], 0.02)

    # ---- whole-part checks ----------------------------------------------
    if root.bRepBodies.count != 1:
        raise RuntimeError("expected 1 body, found %d" % root.bRepBodies.count)
    body.name = NAME
    size = expect_bbox(NAME, body, EXPECT["bbox_mm"])
    overhangs = downward_faces(body, 0.1, 10 * depth_cm)
    if overhangs:
        raise RuntimeError("frame has %d faces that overhang past 45 degrees: %s"
                           % (len(overhangs), overhangs[:6]))
    expect_healthy(ctx)
    report(NAME, bbox_mm=[round(v, 2) for v in size], volume_mm3=round(mm3(body), 1),
           faces=body.faces.count, overhangs=0)
