

# ====================== build logic (hand-written) =======================
# Everything above this line is data generated from spec.json. Everything
# below is the same for every design.

MM = 0.1                # tables are in mm; the API works in cm
VOLUME_TOL = 0.02       # relative, per feature


def _p(name):
    for n, v, _ in PARAMS:
        if n == name:
            return v
    raise KeyError(name)


def _check(label, got_cm3, want_mm3):
    want = want_mm3 / 1000.0
    err = abs(got_cm3 - want) / want
    print("FH letter H: %s %.4f cm3 (expected %.4f, err %.2f%%)"
          % (label, got_cm3, want, 100 * err))
    if err > VOLUME_TOL:
        raise RuntimeError("%s: %.4f cm3, expected %.4f"
                           % (label, got_cm3, want))


def _healthy(feature, label):
    ok = (adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState,)
    if feature.healthState not in ok:
        raise RuntimeError("%s: health %s" % (label, feature.healthState))


# ---- helpers taken from artifacts/biscuits/common.py, where they ran live
# (fixed_sketch trimmed to polylines; the rest unchanged) -----------------

def fixed_sketch(ctx, plane, name, z_cm, polys):
    """Fixed-art sketch: closed polylines at mm coordinates, mapped through
    the sketch's own transform (R6), then fixed. The polygons must be
    pairwise disjoint so the sketch yields exactly one profile each."""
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
            adsk.doEvents()
            prev = lines.addByTwoPoints(prev.endSketchPoint, pts[k])
        lines.addByTwoPoints(prev.endSketchPoint, first.startSketchPoint)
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
    if sk.profiles.count != len(polys):
        raise RuntimeError("%s: %d profiles, expected %d"
                           % (name, sk.profiles.count, len(polys)))
    return sk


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


def cut_up(ctx, profs, dist_expr, targets, name):
    """Cut upward (+normal) from the sketch plane; volume-validated."""
    want = prof_area(profs) * depth_cm(ctx, dist_expr)
    v0 = sum(b.volume for b in targets)
    extrude(ctx, profs, ctx.ops.CutFeatureOperation, dist_expr,
            name + "_cut", participants=targets)
    dv = v0 - sum(b.volume for b in targets)
    if dv < 0.5 * want:
        raise RuntimeError("%s cut removed %.5f of %.5f cm3"
                           % (name, dv, want))


def join_up(ctx, profs, dist_expr, target, name):
    want = prof_area(profs) * depth_cm(ctx, dist_expr)
    v0 = target.volume
    extrude(ctx, profs, ctx.ops.JoinFeatureOperation, dist_expr,
            name + "_join", participants=[target])
    dv = target.volume - v0
    if dv < 0.4 * want:
        raise RuntimeError("%s join added %.5f of %.5f cm3"
                           % (name, dv, want))


def inlay(ctx, sk, target, depth_expr, name):
    """Colour inlay: pocket the target, then fill the pocket with new
    bodies from the same profiles."""
    cut_up(ctx, ctx.all_profiles(sk), depth_expr, [target], name)
    return new_bodies(ctx, ctx.all_profiles(sk), depth_expr, name)


# ---- the blank ----------------------------------------------------------

def _sits_on_bed(depth_c):
    def test(b):
        bb = b.boundingBox
        return (abs(bb.minPoint.z) < 1e-4
                and abs(bb.maxPoint.z - depth_c) < 1e-4)
    return test


def _rim_edges(body, depth_c):
    """The edges round the bed face and the top face, and their total
    length (cm)."""
    rim, length = adsk.core.ObjectCollection.create(), 0.0
    for e in body.edges:  # fusionhelper: allow R11 — collection add, not a document mutation
        bb = e.boundingBox
        flat = abs(bb.maxPoint.z - bb.minPoint.z) < 1e-4
        if flat and (abs(bb.minPoint.z) < 1e-4
                     or abs(bb.minPoint.z - depth_c) < 1e-4):
            rim.add(e)
            length += e.length
    return rim, length


def _chamfer_rims(ctx, body, depth_c, perimeter_mm, want_mm3):
    """Chamfer the rim of both faces. The selection is checked by LENGTH
    (both rims = twice the outline's perimeter), which holds however the
    kernel splits the outline into edges."""
    rim, got = _rim_edges(body, depth_c)
    want = 2 * perimeter_mm * MM
    print("FH letter H: rim %d edges, %.3f cm (expected %.3f)"
          % (rim.count, got, want))
    if abs(got - want) > 0.005 * want:
        raise RuntimeError("rim chamfer: selected %.3f cm of edge, expected "
                           "%.3f" % (got, want))
    v0 = body.volume
    chamfers = ctx.root.features.chamferFeatures
    cinp = chamfers.createInput2()
    cinp.chamferEdgeSets.addEqualDistanceChamferEdgeSet(
        rim, ctx.cbs("edge_ch"), True)
    cf = chamfers.add(cinp)
    cf.name = "h_rim_chamfer"
    _healthy(cf, "rim chamfer")
    _check("rim chamfer removed", v0 - body.volume, want_mm3)


def slab_area_mm2():
    """Sharp-cornered H outline: two legs plus the bar between them."""
    return (2 * _p("leg_w") * _p("letter_h")
            + _p("bar_t") * (_p("letter_w") - 2 * _p("leg_w")))


def slab_fillet_removed_mm3():
    """Eight convex corners lose (1 - pi/4) r^2 each, four concave ones
    gain the same, through the full depth."""
    return 4 * (1 - math.pi / 4) * _p("corner_r") ** 2 * _p("depth")


def slab_perimeter_mm():
    """Outline length once the twelve corners are rounded."""
    return (2 * _p("letter_w") + 4 * _p("letter_h") - 2 * _p("bar_t")
            - 12 * (2 - math.pi / 2) * _p("corner_r"))


def slab_chamfer_removed_mm3():
    """Both face rims. For a closed outline whose corners are all rounded
    at a radius >= c, a strip of width s has area P*s - pi*s^2, so one
    chamfer removes P*c^2/2 - pi*c^3/3."""
    c = _p("edge_ch")
    return 2 * (slab_perimeter_mm() * c * c / 2 - math.pi * c ** 3 / 3)


def build_slab(ctx):
    """Parametric blank: three constrained rectangles (two legs and the
    crossbar), one extrude, fillet, chamfer."""
    root, cbs = ctx.root, ctx.cbs
    sk = root.sketches.add(root.xYConstructionPlane)
    sk.name = "h_outline"
    leg_x = (_p("letter_w") - _p("leg_w")) / 2 * MM      # leg centre, cm
    leg_hu, leg_hv = _p("leg_w") / 2 * MM, _p("letter_h") / 2 * MM
    leg_c = "(letter_w - leg_w) / 2"
    ctx.bound_rect2(sk, (-leg_x, 0.0, 0.0), leg_hu, leg_hv,
                    u_size="leg_w", v_size="letter_h",
                    u_pos=("0 mm - " + leg_c, "leg_w / 2"),
                    v_pos=("0 mm", "letter_h / 2"))
    ctx.bound_rect2(sk, (leg_x, 0.0, 0.0), leg_hu, leg_hv,
                    u_size="leg_w", v_size="letter_h",
                    u_pos=(leg_c, "leg_w / 2"),
                    v_pos=("0 mm", "letter_h / 2"))
    # The bar runs from leg centreline to leg centreline, so its ends sit
    # inside the legs: no collinear overlapping lines, and the regions
    # still union into one outline.
    ctx.bound_rect2(sk, (0.0, 0.0, 0.0), leg_x, _p("bar_t") / 2 * MM,
                    u_size="letter_w - leg_w", v_size="bar_t",
                    u_pos=("0 mm", leg_c),
                    v_pos=("0 mm", "bar_t / 2"))
    if not sk.isFullyConstrained:
        raise RuntimeError("h_outline is not fully constrained")
    area = prof_area(ctx.all_profiles(sk))                # cm2
    want_area = slab_area_mm2() / 100.0
    print("FH letter H: outline %d regions, area %.4f cm2 (expected %.4f)"
          % (sk.profiles.count, area, want_area))
    if abs(area - want_area) / want_area > 0.001:
        raise RuntimeError("outline area %.4f cm2, expected %.4f"
                           % (area, want_area))

    depth_c = ctx.val("depth")
    ext, body = ctx.checked_newbody(ctx.all_profiles(sk), "depth",
                                    _sits_on_bed(depth_c), "h_up")
    ext.name = "h_extrude"
    if ext.bodies.count != 1:
        raise RuntimeError("extrude made %d bodies" % ext.bodies.count)
    body.name = "letter_h"
    v_block = body.volume
    _check("block", v_block, slab_area_mm2() * _p("depth"))

    coll = adsk.core.ObjectCollection.create()
    for e in body.edges:  # fusionhelper: allow R11 — collection add, not a document mutation
        bb = e.boundingBox
        if (bb.maxPoint.z - bb.minPoint.z > 0.5 * depth_c
                and abs(bb.maxPoint.x - bb.minPoint.x) < 1e-4
                and abs(bb.maxPoint.y - bb.minPoint.y) < 1e-4):
            coll.add(e)
    if coll.count != 12:
        raise RuntimeError("corner fillet: %d edges, expected 12"
                           % coll.count)
    fil = root.features.filletFeatures
    finp = fil.createInput()
    finp.edgeSetInputs.addConstantRadiusEdgeSet(coll, cbs("corner_r"), False)
    ff = fil.add(finp)
    ff.name = "h_corner_fillet"
    _healthy(ff, "corner fillet")
    _check("corner fillet removed", v_block - body.volume,
           slab_fillet_removed_mm3())

    _chamfer_rims(ctx, body, depth_c, slab_perimeter_mm(),
                  slab_chamfer_removed_mm3())
    return body


def _nearest(sk, candidates, target_mm):
    """Pick the sketch point whose model position is the intended end."""
    best, best_d = None, 1e9
    for spt in candidates:
        w = sk.sketchToModelSpace(spt.geometry)
        d = math.hypot(w.x - target_mm[0] * MM, w.y - target_mm[1] * MM)
        if d < best_d:
            best, best_d = spt, d
    return best


def build_outline(ctx):
    """Fixed-art blank (the brace legs): one outline of lines and arcs,
    drawn the way pot_lid_author.py draws its profile, then one extrude
    and the rim chamfer. Only depth and edge_ch stay parametric."""
    root, pt = ctx.root, ctx.pt
    sk = root.sketches.add(root.xYConstructionPlane)
    sk.name = "h_outline"
    lines = sk.sketchCurves.sketchLines
    arcs = sk.sketchCurves.sketchArcs

    def sp(p_mm):
        return sk.modelToSketchSpace(pt(p_mm[0] * MM, p_mm[1] * MM, 0.0))

    segs = OUTLINE_SEGS
    if segs[0][0] != "L" or segs[-1][0] != "L":
        raise RuntimeError("outline must start and end on a line")
    first = lines.addByTwoPoints(sp(OUTLINE_START), sp(segs[0][2]))
    cur = first.endSketchPoint
    for i, (kind, mid, end) in enumerate(segs[1:-1], start=1):
        if i % 8 == 0:
            adsk.doEvents()
        if kind == "L":
            ln = lines.addByTwoPoints(cur, sp(end))
            cur = ln.endSketchPoint
        else:
            ac = arcs.addByThreePoints(cur, sp(mid), sp(end))
            cur = _nearest(sk, (ac.startSketchPoint, ac.endSketchPoint), end)
    lines.addByTwoPoints(cur, first.startSketchPoint)    # the last line closes it
    for cv in sk.sketchCurves:
        adsk.doEvents()
        if not cv.isFixed:
            cv.isFixed = True
    for spt in sk.sketchPoints:
        adsk.doEvents()
        if spt.isFullyConstrained or spt.isFixed:
            continue
        spt.isFixed = True
    if sk.profiles.count != 1:
        raise RuntimeError("h_outline profiles %d, expected 1"
                           % sk.profiles.count)

    depth_c = ctx.val("depth")
    ext, body = ctx.checked_newbody(ctx.all_profiles(sk), "depth",
                                    _sits_on_bed(depth_c), "h_up")
    ext.name = "h_extrude"
    if ext.bodies.count != 1:
        raise RuntimeError("extrude made %d bodies" % ext.bodies.count)
    body.name = "letter_h"
    _check("block", body.volume, EXPECT["outline_area_mm2"] * _p("depth"))
    c = _p("edge_ch")
    _chamfer_rims(ctx, body, depth_c, EXPECT["outline_perimeter_mm"],
                  2 * (EXPECT["outline_perimeter_mm"] * c * c / 2
                       - EXPECT["outline_corner_k"] * c ** 3 / 3))
    return body


# ---- lettering ----------------------------------------------------------

def _face_area_at(body, z_cm):
    """Area of the body's horizontal flat faces at height z_cm (cm2)."""
    total = 0.0
    for f in body.faces:
        plane = adsk.core.Plane.cast(f.geometry)
        if not plane or abs(abs(plane.normal.z) - 1.0) > 1e-6:
            continue
        if abs(f.pointOnFace.z - z_cm) < 1e-4:
            total += f.area
    return total


def _over(body, polys, z_cm):
    """True when any of the outlines (mm) lies within the body's bounding
    box, in plan and at height z_cm."""
    bb = body.boundingBox
    lo, hi = bb.minPoint, bb.maxPoint
    if not lo.z - 1e-4 <= z_cm <= hi.z + 1e-4:
        return False
    for poly in polys:
        xs = [x * MM for x, _ in poly]
        ys = [y * MM for _, y in poly]
        if (min(xs) > lo.x - 1e-4 and max(xs) < hi.x + 1e-4
                and min(ys) > lo.y - 1e-4 and max(ys) < hi.y + 1e-4):
            return True
    return False


def letter(ctx, body):
    """Cut the lettering, one ART row at a time. Even nesting levels are
    ink outlines (pocket, and for an inlay fill it with a colour body);
    odd levels are the counters inside letters, put back as body
    material. Each sketch holds one level of one colour, so its polygons
    never nest and never touch. Returns {slot: [colour bodies]}."""
    depth_c = ctx.val("depth")
    planes, inks = {}, {}
    for name, face, slot, level, polys in ART:
        adsk.doEvents()
        d_expr = "inlay_d" if FINISH[face] == "inlay" else "deboss_d"
        if face == "front":
            # the sketch sits one pocket depth below the face and every
            # feature runs up to the face from there
            if d_expr not in planes:
                planes[d_expr] = ctx.plane_at_z("depth - " + d_expr,
                                                "front_" + d_expr)
            plane = planes[d_expr]
            z_cm, face_z = depth_c - ctx.val(d_expr), depth_c
        else:
            plane, z_cm, face_z = ctx.root.xYConstructionPlane, 0.0, 0.0
        sk = fixed_sketch(ctx, plane, name, z_cm, polys)
        profs = ctx.all_profiles(sk)
        want = prof_area(profs)
        a0 = _face_area_at(body, face_z)
        if level % 2 == 0:
            if FINISH[face] == "inlay":
                inks.setdefault(slot, []).extend(
                    inlay(ctx, sk, body, d_expr, name))
            else:
                cut_up(ctx, profs, d_expr, [body], name)
            opened = a0 - _face_area_at(body, face_z)
        else:
            if FINISH[face] == "inlay":
                # only the colour bodies these counters sit inside take
                # part, so no participant is left untouched by the cut
                holed = [b for b in inks[slot] if _over(b, polys, z_cm)]
                if not holed:
                    raise RuntimeError("%s: no colour body to open" % name)
                cut_up(ctx, profs, d_expr, holed, name + "_ink")
            join_up(ctx, profs, d_expr, body, name)
            opened = _face_area_at(body, face_z) - a0
        # The volume checks cannot tell a pocket from a buried cavity. The
        # face can: its area must change by the area of the lettering.
        if abs(opened - want) > 0.1 * want:
            raise RuntimeError("%s: face area changed %.5f cm2, expected %.5f"
                               % (name, opened, want))
        print("FH letter H: %s ok (%d outlines, %.3f cm2)"
              % (name, len(polys), want))
    return inks


def paint(ctx, body, inks):
    """Display colours only, so the result looks like the design page. The
    same steps as `ctl.py paint` in artifacts/biscuits."""
    app, des = ctx.app, ctx.des
    base = None
    libs = app.materialLibraries
    for i in range(libs.count):
        lib = libs.item(i)
        if "ppearance" not in lib.name:
            continue
        aps = lib.appearances
        for j in range(aps.count):
            cand = aps.item(j)
            if cand.name.startswith("Plastic - Matte"):
                base = cand
                break
        if base:
            break
    if base is None:
        print("FH letter H: no base appearance found; nothing painted")
        return
    jobs = [("fh_body", COLOURS["body"], [body])]
    for slot in sorted(inks):
        jobs.append(("fh_ink_%d" % slot, COLOURS["slots"][slot], inks[slot]))
    for nm, rgb, bodies in jobs:
        adsk.doEvents()
        ap = des.appearances.itemByName(nm)     # left by an earlier, undone run
        if not ap:
            ap = des.appearances.addByCopy(base, nm)
        prop = adsk.core.ColorProperty.cast(
            ap.appearanceProperties.itemByName("Color"))
        prop.value = adsk.core.Color.create(rgb[0], rgb[1], rgb[2], 255)  # fusionhelper: allow R5 — an appearance colour, not a model parameter
        for b in bodies:
            adsk.doEvents()
            b.appearance = ap
    print("FH letter H: painted %d groups" % len(jobs))


def run(_context: str):
    app = adsk.core.Application.get()
    ctx = BuildCtx(app)
    root, up, cbs = ctx.root, ctx.up, ctx.cbs

    if root.bRepBodies.count or up.count:
        raise RuntimeError("letter H: run in an empty document "
                           "(%d bodies, %d user parameters present)"
                           % (root.bRepBodies.count, up.count))
    print("FH letter H: design '%s', %s blank" % (DESIGN, SHAPE))
    for name, value, comment in PARAMS:
        adsk.doEvents()
        up.add(name, cbs("%g mm" % value), "mm", comment)

    body = build_slab(ctx) if SHAPE == "slab" else build_outline(ctx)

    v_blank = body.volume
    inks = letter(ctx, body)
    if ART:
        _check("lettering removed from the body", v_blank - body.volume,
               EXPECT["body_removed_mm3"])
    ink_bodies = [b for slot in sorted(inks) for b in inks[slot]]
    if ink_bodies:
        _check("colour bodies", sum(b.volume for b in ink_bodies),
               EXPECT["ink_mm3"])
    if len(ink_bodies) != EXPECT["ink_bodies"]:
        raise RuntimeError("%d colour bodies, expected %d"
                           % (len(ink_bodies), EXPECT["ink_bodies"]))

    bb = body.boundingBox
    size = (10 * (bb.maxPoint.x - bb.minPoint.x),
            10 * (bb.maxPoint.y - bb.minPoint.y),
            10 * (bb.maxPoint.z - bb.minPoint.z))
    want = EXPECT["size_mm"]
    print("FH letter H: bbox %.2f x %.2f x %.2f mm, body %.3f cm3, "
          "%d colour bodies" % (size + (body.volume, len(ink_bodies))))
    for got, exp in zip(size, want):
        if abs(got - exp) > 0.01:
            raise RuntimeError("bbox %s mm, expected %s" % (size, want))
    if root.bRepBodies.count != 1 + len(ink_bodies):
        raise RuntimeError("%d bodies, expected %d"
                           % (root.bRepBodies.count, 1 + len(ink_bodies)))
    paint(ctx, body, inks)
    print("FH letter H: done")
