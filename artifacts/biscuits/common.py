import math

import adsk.core
import adsk.fusion

from fusionhelper.buildkit import BuildCtx

FH_ATTEMPT = 1
FH_OPTS = {"liveness_budget_s": 180}
# The scaffold struts are sunk 0.3 mm into the legs on purpose: a strut
# that only touched the rod (tangent, zero overlap) did not bond.
INTERFERENCE_ALLOWED = [("print_brace", "leg_1"), ("print_brace", "leg_2")]

MM = 0.1  # art constants are written in mm; the API is cm

# Built-in print scaffold (print_brace) and the slot-floor groove its
# lowest strut needs. OFF: the owner prints with slicer tree supports
# through the leg slot instead, which held the legs better than the
# scaffold did (2026-12-02). Set True to build the scaffold again.
SCAFFOLD = False


# ---- pure-python art generators (all coordinates mm) -------------------

def arc_pts(cx, cy, r, a0_deg, a1_deg, n):
    out = []
    for i in range(n + 1):
        a = math.radians(a0_deg + (a1_deg - a0_deg) * i / n)
        out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def stroke(centre, w):
    """Closed polygon of constant width w around an open centreline."""
    n = len(centre)
    left, right = [], []
    for i in range(n):
        x0, y0 = centre[max(i - 1, 0)]
        x1, y1 = centre[min(i + 1, n - 1)]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        nx, ny = -dy / ln, dx / ln
        x, y = centre[i]
        left.append((x + nx * w / 2, y + ny * w / 2))
        right.append((x - nx * w / 2, y - ny * w / 2))
    return left + right[::-1]


def stroke_round(centre, w, n=4):
    """Like stroke() but with semicircular ends, so a closed spline
    through the points is smooth all the way round."""
    body = stroke(centre, w)
    half = len(body) // 2
    left, right = body[:half], body[half:]

    def cap(p_from, p_to):
        mx, my = (p_from[0] + p_to[0]) / 2, (p_from[1] + p_to[1]) / 2
        a0 = math.degrees(math.atan2(p_from[1] - my, p_from[0] - mx))
        return arc_pts(mx, my, w / 2, a0, a0 - 180, n)[1:-1]

    return left + cap(left[-1], right[0]) + right + cap(right[-1], left[0])


def smile(cx, cy, r, w, half_span_deg=55, n=12):
    return stroke(arc_pts(cx, cy, r, 270 - half_span_deg,
                          270 + half_span_deg, n), w)


def capsule(ax, ay, bx, by, w, n=6, n_side=4):
    """Round-ended bar from A to B, width w. The straight sides carry
    intermediate points so a closed spline through the outline stays
    straight along them."""
    ang = math.degrees(math.atan2(by - ay, bx - ax))
    end_b = arc_pts(bx, by, w / 2, ang - 90, ang + 90, n)
    end_a = arc_pts(ax, ay, w / 2, ang + 90, ang + 270, n)

    def side(p, q):
        return [(p[0] + (q[0] - p[0]) * k / n_side,
                 p[1] + (q[1] - p[1]) * k / n_side)
                for k in range(1, n_side)]

    return end_b + side(end_b[-1], end_a[0]) + end_a + side(end_a[-1], end_b[0])


def spiral(cx, cy, r0, r1, turns, a0_deg, n):
    pts = []
    for i in range(n + 1):
        a = math.radians(a0_deg + 360.0 * turns * i / n)
        r = r0 + (r1 - r0) * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def in_poly(x, y, poly):
    inside = False
    for i in range(len(poly)):
        x0, y0 = poly[i - 1]
        x1, y1 = poly[i]
        if (y0 > y) != (y1 > y) and x < x0 + (x1 - x0) * (y - y0) / (y1 - y0):
            inside = not inside
    return inside


def mirror(poly, sx, sy):
    return [(x * sx, y * sy) for x, y in poly]


def clip_rect(poly, x0, y0, x1, y1):
    """Sutherland-Hodgman clip of a convex polygon to a rectangle."""
    def clip(pts, inside, cross):
        out = []
        for i in range(len(pts)):
            a, b = pts[i - 1], pts[i]
            ia, ib = inside(a), inside(b)
            if ia and ib:
                out.append(b)
            elif ia and not ib:
                out.append(cross(a, b))
            elif ib:
                out.append(cross(a, b))
                out.append(b)
        return out

    def xcross(xv):
        return lambda a, b: (xv, a[1] + (b[1] - a[1]) * (xv - a[0])
                             / (b[0] - a[0]))

    def ycross(yv):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (yv - a[1])
                             / (b[1] - a[1]), yv)

    pts = list(poly)
    for inside, cross in (
            (lambda p: p[0] >= x0, xcross(x0)),
            (lambda p: p[0] <= x1, xcross(x1)),
            (lambda p: p[1] >= y0, ycross(y0)),
            (lambda p: p[1] <= y1, ycross(y1))):
        if len(pts) < 3:
            return []
        pts = clip(pts, inside, cross)
    clean = []
    for p in pts:
        if not clean or math.hypot(p[0] - clean[-1][0],
                                   p[1] - clean[-1][1]) > 1e-6:
            clean.append(p)
    if len(clean) > 1 and math.hypot(clean[0][0] - clean[-1][0],
                                     clean[0][1] - clean[-1][1]) < 1e-6:
        clean.pop()
    return clean


def poly_area(poly):
    s = 0.0
    for i in range(len(poly)):
        x0, y0 = poly[i - 1]
        x1, y1 = poly[i]
        s += x0 * y1 - x1 * y0
    return abs(s) / 2


# ---- Fusion helpers -----------------------------------------------------

def fillet_corners(ctx, body, radius_expr, name):
    """Round the four vertical corner edges of a rectangular slab."""
    coll = adsk.core.ObjectCollection.create()
    for e in body.edges:  # fusionhelper: allow R11 — collection add, not a document mutation
        bb = e.boundingBox
        if (bb.maxPoint.z - bb.minPoint.z > 0.1
                and abs(bb.maxPoint.x - bb.minPoint.x) < 1e-4
                and abs(bb.maxPoint.y - bb.minPoint.y) < 1e-4):
            coll.add(e)
    if coll.count != 4:
        raise RuntimeError("%s: %d corner edges" % (name, coll.count))
    v0 = body.volume
    fil = ctx.root.features.filletFeatures
    inp = fil.createInput()
    inp.edgeSetInputs.addConstantRadiusEdgeSet(
        coll, ctx.cbs(radius_expr), False)
    f = fil.add(inp)
    f.name = name
    ok = (adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState,)
    if f.healthState not in ok or v0 - body.volume < 1e-4:
        raise RuntimeError("%s: health %s dv %.5f"
                           % (name, f.healthState, v0 - body.volume))


def ring_profile(sk):
    ring = adsk.core.ObjectCollection.create()
    for pr in sk.profiles:  # fusionhelper: allow R11 — collection add, not a document mutation
        if pr.profileLoops.count == 2:
            ring.add(pr)
    if ring.count != 1:
        raise RuntimeError("%s: %d ring profiles" % (sk.name, ring.count))
    return ring


def emboss(ctx, profs, target, name):
    """Bevelled raised relief: tapered join, relief_h high. The taper
    sign is measured (must narrow), never assumed."""
    prism = prof_area(profs) * ctx.val("relief_h")
    v0 = target.volume
    # Once a sign is known to narrow, only that sign is ever tried: the
    # widening sign self-intersects on tight strokes and raises
    # (ASM_INCONS_REL) instead of returning something checkable. So the
    # FIRST emboss of a build must be a simple shape (ring / frame).
    signs = ctx._resolved.get("emboss_sign",
                              ("-emboss_taper", "emboss_taper"))
    for taper in signs:
        adsk.doEvents()
        f = extrude(ctx, profs, ctx.ops.JoinFeatureOperation, "relief_h",
                    name + "_emboss", participants=[target], taper=taper)
        dv = target.volume - v0
        if 0.25 * prism < dv < 0.95 * prism:
            ctx._resolved["emboss_sign"] = (taper,)
            return
        f.deleteMe()
    raise RuntimeError("%s emboss never narrowed (prism %.5f)"
                       % (name, prism))


def top_edge_keys(body, z_cm):
    """Flat edges of `body` lying at height z_cm, keyed by plan bbox."""
    out = {}
    for e in body.edges:
        bb = e.boundingBox
        if (abs(bb.maxPoint.z - z_cm) < 1e-4
                and abs(bb.minPoint.z - z_cm) < 1e-4):
            out[(round(bb.minPoint.x, 4), round(bb.minPoint.y, 4),
                 round(bb.maxPoint.x, 4), round(bb.maxPoint.y, 4))] = e
    return out


def soften_new_tops(ctx, body, z_cm, before, radius_expr, name):
    """Round the top edges that appeared at z_cm since `before` was
    taken (i.e. the relief just embossed). Earlier, already-rounded
    relief keeps flat-top edges at the same height, so edges are
    selected by what is NEW, never by height alone."""
    coll = adsk.core.ObjectCollection.create()
    for key, e in top_edge_keys(body, z_cm).items():  # fusionhelper: allow R11 — collection add, not a document mutation
        if key not in before:
            coll.add(e)
    if coll.count < 1:
        raise RuntimeError("%s: no new top edges" % name)
    v0 = body.volume
    fil = ctx.root.features.filletFeatures
    inp = fil.createInput()
    inp.edgeSetInputs.addConstantRadiusEdgeSet(
        coll, ctx.cbs(radius_expr), True)
    f = fil.add(inp)
    f.name = name
    ok = (adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState,)
    if f.healthState not in ok or v0 - body.volume < 1e-6:
        raise RuntimeError("%s: health %s dv %.6f"
                           % (name, f.healthState, v0 - body.volume))


def fillet_rims(ctx, body, radius_expr, name, z_cm, min_span_cm=3.0):
    """Fillet the body's flat outer rim at height z_cm. Edges are picked
    by predicate (R4): planar at that z and spanning most of the part.
    add() can succeed while the fillet errors, so health and volume are
    both checked."""
    coll = adsk.core.ObjectCollection.create()
    for e in body.edges:  # fusionhelper: allow R11 — collection add, not a document mutation
        bb = e.boundingBox
        if (abs(bb.maxPoint.z - z_cm) < 1e-4
                and abs(bb.minPoint.z - z_cm) < 1e-4
                and bb.maxPoint.x - bb.minPoint.x > min_span_cm):
            coll.add(e)
    if coll.count < 1:
        raise RuntimeError("%s: %d rim edges" % (name, coll.count))
    v0 = body.volume
    fil = ctx.root.features.filletFeatures
    inp = fil.createInput()
    inp.edgeSetInputs.addConstantRadiusEdgeSet(
        coll, ctx.cbs(radius_expr), True)
    f = fil.add(inp)
    f.name = name
    ok = (adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState,)
    if f.healthState not in ok or v0 - body.volume < 1e-4:
        raise RuntimeError("%s: health %s dv %.5f"
                           % (name, f.healthState, v0 - body.volume))


def fixed_sketch(ctx, plane, name, z_cm, polys=(), circles=(), splines=()):
    """Fixed-art sketch: closed polylines and circles at mm coordinates,
    mapped through the sketch's own transform (R6), then fixed."""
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
    for (x, y, r) in circles:
        adsk.doEvents()
        sk.sketchCurves.sketchCircles.addByCenterRadius(
            sk.modelToSketchSpace(ctx.pt(x * MM, y * MM, z_cm)), r * MM)
    for sp_pts in splines:
        adsk.doEvents()
        coll = adsk.core.ObjectCollection.create()
        for x, y in sp_pts:  # fusionhelper: allow R11 — collection add, not a document mutation
            coll.add(sk.modelToSketchSpace(ctx.pt(x * MM, y * MM, z_cm)))
        spl = sk.sketchCurves.sketchFittedSplines.add(coll)
        spl.isClosed = True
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
    want = len(polys) + len(circles) + len(splines)
    if sk.profiles.count != want:
        raise RuntimeError("%s: %d profiles, expected %d"
                           % (name, sk.profiles.count, want))
    return sk


def prof_area(profs):
    total = 0.0
    for i in range(profs.count):
        total += profs.item(i).areaProperties().area
    return total


def depth_cm(ctx, expr):
    return ctx.des.unitsManager.evaluateExpression(expr, "cm")


def extrude(ctx, profs, op, dist_expr, name, participants=None, taper=None):
    inp = ctx.extrudes.createInput(profs, op)
    ext = adsk.fusion.DistanceExtentDefinition.create(ctx.cbs(dist_expr))
    if taper is None:
        inp.setOneSideExtent(ext, ctx.dirs.PositiveExtentDirection)
    else:
        inp.setOneSideExtent(ext, ctx.dirs.PositiveExtentDirection,
                             ctx.cbs(taper))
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


def inlay(ctx, sk, target, depth_expr, name, sink_expr=None):
    """Colour inlay: pocket the target, then fill the pocket floor with
    new bodies from the same profiles. With sink_expr the pocket is that
    much deeper than the inlay, so the colour sits recessed below the
    face (the sketch plane must be at face - sink - depth)."""
    profs = ctx.all_profiles(sk)
    pocket = depth_expr if sink_expr is None else (
        "(%s) + (%s)" % (sink_expr, depth_expr))
    cut_up(ctx, profs, pocket, [target], name)
    return new_bodies(ctx, ctx.all_profiles(sk), depth_expr, name)


def plane_at_y(ctx, expr, name, y_cm):
    """XZ-parallel datum at world y = y_cm. The offset sign is measured,
    never assumed (R6)."""
    for e in (expr, "-(%s)" % expr):
        adsk.doEvents()
        pin = ctx.planes.createInput()
        pin.setByOffset(ctx.root.xZConstructionPlane, ctx.cbs(e))
        pl = ctx.planes.add(pin)
        if abs(pl.geometry.origin.y - y_cm) < 1e-4:
            pl.name = name
            return pl
        pl.deleteMe()
    raise RuntimeError("no offset sign puts %s at y=%.3f" % (name, y_cm))


# ---- print-in-place ball-jointed legs ----------------------------------
# Printed with the biscuit on its back and both legs straight up. Fixed
# art (mm). Each leg: thigh (hip ball + rod + knee bowl) and shin (knee
# ball + rod). Balls are teardrops (45 deg cone underneath) so nothing
# starts on a shallow overhang; each ball tip sits one layer above its
# socket floor and thin break-away tabs hold the tower rigid while it
# prints. Sockets wrap 44 deg past the equator: ball 8.0 through a 6.16
# opening, so the joint cannot pull out, and the 4.8 slot lets the neck
# (4.0) swing 90 deg: hip slot towards the bottom edge, knee slot the
# same way so a seated shin hangs down.
J_BALL_R = 4.0
J_GAP = 0.4            # radial ball-to-socket clearance (0.3 printed stiff)
J_CAV_R = J_BALL_R + J_GAP
J_OUT_R = 6.7          # knee bowl outer radius: 1.25 wall outside the tip
                       # channel (5.45); 7.2 made the custard's two bowls
                       # (hips 14 apart) clash by 1.7 mm3
J_RECESS_R = 4.1       # hip recess radius; tab corner reaches 3.90
                       # (3.9 recess + 3.7 tab clipped the wall, 0.01 mm3)
J_NECK_R = 2.3         # 4.0 mm necks snapped before the welds did
J_ROD_R = 3.1
J_LIP = 3.0            # where the shaft slot starts, above the ball centre
# Collar: the socket closes in above the ball to a snug ring round the
# neck. Printed 2026-12-03: with an 8.2 mm well round a 4.6 mm neck the
# leg could tip ~13 deg on its pin, and a knock at neck height turned
# the (always +X) leg to spaghetti although the ball had printed. The
# collar covers +Y and both X sides; -Y is the slot the leg swings into.
J_COLLAR_R = J_NECK_R + 0.3
J_COLLAR_TOP = 6.5     # collar ends here above the ball centre (neck: 7.0)
J_SLOT_W = 5.4
J_SLOT_FLOOR = 2.6     # slot floor below ball centre
J_TAB = (3.0, 0.4)     # break-away tab width, height


def arc_rz(zc, r, lat0_deg, lat1_deg, n):
    out = []
    for i in range(n + 1):
        a = math.radians(lat0_deg + (lat1_deg - lat0_deg) * i / n)
        out.append((r * math.cos(a), zc + r * math.sin(a)))
    return out


def j_ball_lower(zc):
    """Teardrop ball from its flat tip up to the neck."""
    s = J_BALL_R * math.sqrt(2)
    neck_lat = math.degrees(math.acos(J_NECK_R / J_BALL_R))
    return ([(0.0, zc - s + J_TIP_R), (J_TIP_R, zc - s + J_TIP_R)]
            + arc_rz(zc, J_BALL_R, -45, neck_lat, 14)
            + [(J_NECK_R, zc + 7.0), (J_ROD_R, zc + 7.0 + J_ROD_R - J_NECK_R)])


def j_floor_z(zc):
    return zc - J_CAV_R * math.sqrt(2) + 0.7


def j_cavity_inner(zc):
    """Socket wall from the collar down to the flat floor (r, z): a 45 deg
    cone from the collar ring out to the sphere at latitude 45 deg (never
    steeper than 45 deg over the ball), then the sphere, then the pocket."""
    r45 = J_CAV_R / math.sqrt(2)
    z_ring = zc + r45 + (r45 - J_COLLAR_R)
    return ([(J_COLLAR_R, z_ring)]
            + arc_rz(zc, J_CAV_R, 45, -45, 14)
            + [(0.7, j_floor_z(zc)), (0.0, j_floor_z(zc))])


def j_shin_profile(zk, z_end):
    return (j_ball_lower(zk)
            + [(J_ROD_R, z_end - 0.6), (J_ROD_R - 0.6, z_end), (0.0, z_end)])


def j_socket_cut_profile(zc):
    inner = j_cavity_inner(zc)
    top = zc + J_LIP + 8.0
    return ([(0.0, top), (J_RECESS_R, top),
             (J_RECESS_R, zc + J_COLLAR_TOP),
             (J_COLLAR_R, zc + J_COLLAR_TOP)] + inner)


def revolve_rz(ctx, plane, name, pts_rz, cx_mm, y_mm, op, participants=None):
    """Revolve a closed (r, z) polygon about the vertical axis through
    (cx_mm, y_mm). The polygon must have exactly one edge on the axis."""
    sk = ctx.root.sketches.add(plane)
    sk.name = name + "_profile"
    sk.isComputeDeferred = True
    lines = sk.sketchCurves.sketchLines
    pts = [sk.modelToSketchSpace(ctx.pt((cx_mm + r) * MM, y_mm * MM, z * MM))
           for r, z in pts_rz]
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
    if sk.profiles.count != 1:
        raise RuntimeError("%s: %d profiles" % (name, sk.profiles.count))
    axis = None
    for ln in sk.sketchCurves.sketchLines:
        s = sk.sketchToModelSpace(ln.startSketchPoint.geometry)
        e = sk.sketchToModelSpace(ln.endSketchPoint.geometry)
        if (abs(s.x - cx_mm * MM) < 1e-5 and abs(e.x - cx_mm * MM) < 1e-5
                and abs(s.z - e.z) > 1e-4):
            axis = ln
    if axis is None:
        raise RuntimeError("%s: no axis line" % name)
    rev = ctx.root.features.revolveFeatures
    rinp = rev.createInput(sk.profiles.item(0), axis, op)
    rinp.setAngleExtent(False, ctx.cbs("360 deg"))
    if participants is not None:
        rinp.participantBodies = participants
    f = rev.add(rinp)
    f.name = name
    return f


# ---- print welds: what holds a leg while it prints ----------------------
# Print result 2026-11-30 (jam biscuit, 0.2 mm layers): the ball let go of
# the socket floor. The tip sat 0.22 mm above the floor - one whole layer
# of air - so the leg's first layer was a 1 mm disc printed on nothing,
# and nothing else touched the leg until the tab 8 mm higher. Now:
#  * the tip flat (J_TIP_R) sits ON a pedestal with zero gap, so its
#    first layer is printed onto solid plastic;
#  * two ribs on the hinge-axis sides of the socket touch the ball's
#    lower cone (coincident faces) and steady it from about 4 mm up.
# Both break at the interface when the leg is first twisted. The ribs
# sit on the hinge axis, where the swinging cone only grazes them
# (under 0.02 mm at their edges, analytically).
J_TIP_R = 0.6          # ball tip flat radius
J_PIN_R = 0.6          # support pin under the tip (must snap, not hold);
                       # 0.4 let one of two legs shift (print 2026-12-01)
J_LOW_D = 2.6          # lowest scaffold contact, mm below the ball centre
J_GROOVE_W = 1.6       # groove in the slot floor that the low strut runs in


def j_low_contact(hip_y, zc):
    """(y, z) where the lowest scaffold strut meets the ball's -Y face."""
    return (hip_y - math.sqrt(J_BALL_R ** 2 - J_LOW_D ** 2), zc - J_LOW_D)
J_RIB_HALF_DEG = 11.0  # rib half-width about the hinge axis
J_RIB_DEPTH = (3.35, 4.6)   # rib band, mm below the ball centre


def body_containing(ctx, bodies, x_mm, y_mm, z_mm):
    p = ctx.pt(x_mm * MM, y_mm * MM, z_mm * MM)
    inside = adsk.fusion.PointContainment.PointInsidePointContainment
    hits = [b for b in bodies if b.pointContainment(p) == inside]
    if len(hits) != 1:
        raise RuntimeError("%d bodies contain (%.2f, %.2f, %.2f)"
                           % (len(hits), x_mm, y_mm, z_mm))
    return hits[0]


def weld_pedestal(ctx, bodies, name, cx_mm, y_mm, zc):
    """Column under the ball tip, top face coincident with the tip flat."""
    z_tip = zc - J_BALL_R * math.sqrt(2) + J_TIP_R
    z0 = zc - 5.7                     # below the tip channel floor (5.45)
    target = body_containing(ctx, bodies, cx_mm, y_mm, z0 - 0.3)
    pl = ctx.plane_at_z("%g mm" % z0, name + "_plane")
    sk = fixed_sketch(ctx, pl, name + "_sketch", z0 * MM,
                      circles=[(cx_mm, y_mm, J_PIN_R)])
    v0 = target.volume
    extrude(ctx, ctx.all_profiles(sk), ctx.ops.JoinFeatureOperation,
            "%g mm" % (z_tip - z0), name, participants=[target])
    if target.volume - v0 < 1e-5:
        raise RuntimeError("%s added nothing" % name)
    return z_tip


def weld_ribs(ctx, plane, bodies, name, cx_mm, y_mm, zc):
    """Two ribs filling the 0.3 mm gap between ball cone and socket, one
    each side on the hinge (X) axis, joined to the body they sit in."""
    s = J_BALL_R * math.sqrt(2)
    d_mid = (J_RIB_DEPTH[0] + J_RIB_DEPTH[1]) / 2
    target = body_containing(ctx, bodies, cx_mm + (s - d_mid) + 1.3, y_mm,
                             zc - d_mid)
    bb = target.boundingBox
    d0 = max(J_RIB_DEPTH[0], zc - bb.maxPoint.z / MM + 0.05)
    d1 = min(J_RIB_DEPTH[1], zc - bb.minPoint.z / MM - 0.05)
    if d1 - d0 < 0.5:
        raise RuntimeError("%s: rib band only %.2f mm" % (name, d1 - d0))
    sk = ctx.root.sketches.add(plane)
    sk.name = name + "_profile"
    lines = sk.sketchCurves.sketchLines

    def at(r, z):
        return sk.modelToSketchSpace(ctx.pt((cx_mm + r) * MM, y_mm * MM, z * MM))

    for sx in (1, -1):
        adsk.doEvents()
        # inner edge ON the ball cone (r = s - depth); outer edge 0.9 mm
        # further out, inside the socket wall, so the rib is rooted
        quad = [(sx * (s - d1), zc - d1), (sx * (s - d1 + 0.9), zc - d1),
                (sx * (s - d0 + 0.9), zc - d0), (sx * (s - d0), zc - d0)]
        first = lines.addByTwoPoints(at(*quad[0]), at(*quad[1]))
        l2 = lines.addByTwoPoints(first.endSketchPoint, at(*quad[2]))
        l3 = lines.addByTwoPoints(l2.endSketchPoint, at(*quad[3]))
        lines.addByTwoPoints(l3.endSketchPoint, first.startSketchPoint)
    axis = lines.addByTwoPoints(at(0.0, zc - 6.5), at(0.0, zc - 2.0))
    for c in sk.sketchCurves:
        adsk.doEvents()
        if not c.isFixed:
            c.isFixed = True
    for sp in sk.sketchPoints:
        adsk.doEvents()
        if sp.isFullyConstrained or sp.isFixed:
            continue
        sp.isFixed = True
    if sk.profiles.count != 2:
        raise RuntimeError("%s: %d profiles" % (name, sk.profiles.count))
    v0 = target.volume
    rev = ctx.root.features.revolveFeatures
    rinp = rev.createInput(ctx.all_profiles(sk), axis,
                           ctx.ops.JoinFeatureOperation)
    rinp.setAngleExtent(True, ctx.cbs("%g deg" % (2 * J_RIB_HALF_DEG)))
    rinp.participantBodies = [target]
    f = rev.add(rinp)
    f.name = name
    if target.volume - v0 < 1e-5:
        raise RuntimeError("%s added nothing" % name)
    return d0, d1


def tip_channel(ctx, plane, name, cx_mm, y_mm, zc, bodies):
    """Relief for the teardrop tip. The ball's 45 deg underside reaches
    5.16 mm from the ball centre, outside the 4.3 socket sphere, so a
    snug socket jams the joint (measured: 3.5 mm3 clash through the
    swing). This sweeps the tip pocket about the hinge (X) axis from
    straight-down round to 135 deg on the +Y side, so the tip can follow
    a 90 deg swing; stopping at 135 deg makes the end face a 45 deg
    roof. The sweep direction is measured by point containment."""
    s2 = J_CAV_R * math.sqrt(2)
    # Hexagon, 0.14 mm proud of the pocket cone everywhere and with its
    # top edge well inside the socket sphere. Measured the hard way: a
    # top edge outside the sphere leaves 0.38 mm slivers hanging
    # (probe_face), and sides exactly ON the pocket cone (tangent to
    # the sphere) made the boolean return garbage volumes.
    c = s2 + 0.2
    wide, top, floor = 3.3, 2.0, 5.45
    quad = [(-wide, zc - top), (wide, zc - top), (wide, zc - (c - wide)),
            (c - floor, zc - floor), (-(c - floor), zc - floor),
            (-wide, zc - (c - wide))]
    sk = ctx.root.sketches.add(plane)
    sk.name = name + "_profile"
    lines = sk.sketchCurves.sketchLines
    pts = [sk.modelToSketchSpace(ctx.pt((cx_mm + x) * MM, y_mm * MM, z * MM))
           for x, z in quad]
    first = lines.addByTwoPoints(pts[0], pts[1])
    prev = first
    for k in range(2, len(pts)):
        adsk.doEvents()
        prev = lines.addByTwoPoints(prev.endSketchPoint, pts[k])
    lines.addByTwoPoints(prev.endSketchPoint, first.startSketchPoint)
    axis = lines.addByTwoPoints(
        sk.modelToSketchSpace(ctx.pt((cx_mm - 3) * MM, y_mm * MM, zc * MM)),
        sk.modelToSketchSpace(ctx.pt((cx_mm + 3) * MM, y_mm * MM, zc * MM)))
    for c in sk.sketchCurves:
        adsk.doEvents()
        if not c.isFixed:
            c.isFixed = True
    for sp in sk.sketchPoints:
        adsk.doEvents()
        if sp.isFullyConstrained or sp.isFixed:
            continue
        sp.isFixed = True
    if sk.profiles.count != 1:
        raise RuntimeError("%s: %d profiles" % (name, sk.profiles.count))
    probe = ctx.pt(cx_mm * MM, (y_mm + 4.9) * MM, zc * MM)
    inside = adsk.fusion.PointContainment.PointInsidePointContainment
    rev = ctx.root.features.revolveFeatures
    for ang in ("135 deg", "-135 deg"):
        adsk.doEvents()
        rinp = rev.createInput(sk.profiles.item(0), axis,
                               ctx.ops.CutFeatureOperation)
        rinp.setAngleExtent(False, ctx.cbs(ang))
        rinp.participantBodies = bodies
        v0 = sum(b.volume for b in bodies)
        f = rev.add(rinp)
        dv = v0 - sum(b.volume for b in bodies)
        if (all(b.pointContainment(probe) != inside for b in bodies)
                and 0.005 < dv < 0.25):
            f.name = name
            return
        print("FH %s %s rejected dv %.5f" % (name, ang, dv))
        f.deleteMe()
    raise RuntimeError("%s: neither sweep direction opened +Y" % name)


CHEEK_H = 0.9      # rosy cheek dome height above the face, mm


def domed_cheeks(ctx, target, cheeks, face_z, inlay_mm):
    """Rosy cheeks as true spherical caps: a plug filling the inlay
    pocket with a spherical cap rising CHEEK_H above the face. Fixed art
    in z (revolved profile), so the pocket is cut by a revolve at the
    same fixed heights and open upward: a pocket on a parameter-driven
    plane moved under a thickness edit and buried the plug (verify:
    edit.introduces_clash). cheeks = [(x, y, r)] mm, all at one y."""
    y = cheeks[0][1]
    pl = plane_at_y(ctx, "%g mm" % abs(y), "cheek_plane", y * MM)
    out = []
    for n, (x, _y, r) in enumerate(cheeks):
        adsk.doEvents()
        big_r = (r * r + CHEEK_H * CHEEK_H) / (2 * CHEEK_H)
        zc = face_z + CHEEK_H - big_r
        a0 = math.degrees(math.asin((face_z - zc) / big_r))
        prof = ([(0.0, face_z - inlay_mm), (r, face_z - inlay_mm)]
                + arc_rz(zc, big_r, a0, 90, 10))
        prof[-1] = (0.0, face_z + CHEEK_H)
        pocket = [(0.0, face_z - inlay_mm), (r, face_z - inlay_mm),
                  (r, face_z + 5.0), (0.0, face_z + 5.0)]
        v0 = target.volume
        revolve_rz(ctx, pl, "cheek_pocket_%d" % (n + 1), pocket, x, y,
                   ctx.ops.CutFeatureOperation, [target])
        if v0 - target.volume < 1e-4:
            raise RuntimeError("cheek pocket %d cut nothing" % (n + 1))
        f = revolve_rz(ctx, pl, "cheek_%d" % (n + 1), prof, x, y,
                       ctx.ops.NewBodyFeatureOperation)
        body = f.bodies.item(0)
        body.name = "cheek_%d" % (n + 1)
        out.append(body)
    return out


def round_poly(pts, radii, n_arc=6, seg=4.0):
    """Closed polygon with each corner rounded to its own radius and the
    straights subdivided, as a point list for a closed spline. Works for
    convex and concave corners alike."""
    m = len(pts)
    corners = []
    for i in range(m):
        ax, ay = pts[i - 1]
        px, py = pts[i]
        bx, by = pts[(i + 1) % m]
        ux, uy = ax - px, ay - py
        vx, vy = bx - px, by - py
        lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
        ux, uy, vx, vy = ux / lu, uy / lu, vx / lv, vy / lv
        phi = math.acos(max(-1.0, min(1.0, ux * vx + uy * vy)))
        r = radii[i]
        t = r / math.tan(phi / 2)
        if t > 0.49 * min(lu, lv):
            raise ValueError("corner %d: radius %.2f does not fit" % (i, r))
        t1 = (px + ux * t, py + uy * t)
        t2 = (px + vx * t, py + vy * t)
        bl = math.hypot(ux + vx, uy + vy)
        d = r / math.sin(phi / 2)
        cx, cy = px + (ux + vx) / bl * d, py + (uy + vy) / bl * d
        a1 = math.atan2(t1[1] - cy, t1[0] - cx)
        a2 = math.atan2(t2[1] - cy, t2[0] - cx)
        da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        arc = [(cx + r * math.cos(a1 + da * k / n_arc),
                cy + r * math.sin(a1 + da * k / n_arc))
               for k in range(n_arc + 1)]
        corners.append(arc)
    out = []
    for i in range(m):
        arc = corners[i]
        out += arc
        nxt = corners[(i + 1) % m][0]
        x0, y0 = arc[-1]
        ln = math.hypot(nxt[0] - x0, nxt[1] - y0)
        k = int(ln // seg)
        for j in range(1, k + 1):
            f = j / (k + 1)
            out.append((x0 + (nxt[0] - x0) * f, y0 + (nxt[1] - y0) * f))
    return out


def domes(ctx, target, items, face_z, inlay_mm, name, height):
    """Coloured spherical caps (lights, baubles): a plug filling a pocket
    `inlay_mm` deep with a cap rising `height` above the face. Fixed art
    in z, pocket cut by a revolve at the same heights and open upward
    (see domed_cheeks). items = [(x, y, r)] mm, any y."""
    out = []
    planes = {}
    for n, (x, y, r) in enumerate(items):
        adsk.doEvents()
        key = round(y, 4)
        if key not in planes:
            planes[key] = plane_at_y(ctx, "%g mm" % abs(y),
                                     "%s_plane_%d" % (name, len(planes) + 1),
                                     y * MM)
        pl = planes[key]
        big_r = (r * r + height * height) / (2 * height)
        zc = face_z + height - big_r
        a0 = math.degrees(math.asin((face_z - zc) / big_r))
        prof = ([(0.0, face_z - inlay_mm), (r, face_z - inlay_mm)]
                + arc_rz(zc, big_r, a0, 90, 10))
        prof[-1] = (0.0, face_z + height)
        pocket = [(0.0, face_z - inlay_mm), (r, face_z - inlay_mm),
                  (r, face_z + 5.0), (0.0, face_z + 5.0)]
        v0 = target.volume
        revolve_rz(ctx, pl, "%s_pocket_%d" % (name, n + 1), pocket, x, y,
                   ctx.ops.CutFeatureOperation, [target])
        if v0 - target.volume < 1e-5:
            raise RuntimeError("%s pocket %d cut nothing" % (name, n + 1))
        f = revolve_rz(ctx, pl, "%s_%d" % (name, n + 1), prof, x, y,
                       ctx.ops.NewBodyFeatureOperation)
        body = f.bodies.item(0)
        body.name = "%s_%d" % (name, n + 1)
        out.append(body)
    return out


def cut_some(ctx, profs, dist_expr, targets, name, min_dv):
    v0 = sum(b.volume for b in targets)
    extrude(ctx, profs, ctx.ops.CutFeatureOperation, dist_expr,
            name + "_cut", participants=targets)
    dv = v0 - sum(b.volume for b in targets)
    if dv < min_dv:
        raise RuntimeError("%s cut removed only %.5f cm3" % (name, dv))


def j_tabs(cx, cy):
    """One wide break-away tab on the +Y side of a neck. Measured
    (probe_joints): tabs on the +-X sides stay on the neck as nubs and
    foul the socket wall through the 90 deg swing; a +Y nub rides over
    the rim and ends above the slot, so it never touches anything."""
    hw = J_TAB[0] / 2
    return [[(cx - hw, cy + 1.5), (cx + hw, cy + 1.5),
             (cx + hw, cy + 3.6), (cx - hw, cy + 3.6)]]


J_LEG = 27.0           # hip centre to leg end (single-segment leg)


def jointed_legs(ctx, bodies, hip_x, hip_y, face_z, ribs=False):
    """Cut two hip sockets into `bodies` and build two print-in-place
    single-segment legs standing in them. hip_x / hip_y / face_z in mm.

    Print feedback 2026-11-22: (1) hips near the front face made the
    biscuit over-balance, so the ball now sits at MID thickness with a
    well down from the face; (2) the two-segment leg was too long and
    the part that survived (hip to knee) stood and sat well, so the knee
    joint and shin are gone. Returns (legs, zc, z_end)."""
    zc = face_z / 2.0
    z_end = zc + J_LEG
    new_op = ctx.ops.NewBodyFeatureOperation
    pl = plane_at_y(ctx, "%g mm" % abs(hip_y), "hip_plane", hip_y * MM)
    v0 = sum(b.volume for b in bodies)
    legs = []
    for n, sx in enumerate((1, -1)):
        adsk.doEvents()
        cx = sx * hip_x
        tag = "_%d" % (n + 1)
        revolve_rz(ctx, pl, "hip_socket" + tag, j_socket_cut_profile(zc),
                   cx, hip_y, ctx.ops.CutFeatureOperation, bodies)
        fl = revolve_rz(ctx, pl, "leg" + tag, j_shin_profile(zc, z_end),
                        cx, hip_y, new_op)
        leg = fl.bodies.item(0)
        leg.name = "leg" + tag
        tip_channel(ctx, pl, "hip_tip_channel" + tag, cx, hip_y, zc,
                    bodies)
        weld_pedestal(ctx, bodies, "tip_pedestal" + tag, cx, hip_y, zc)
        if ribs:
            weld_ribs(ctx, pl, bodies, "socket_ribs" + tag, cx, hip_y, zc)
        legs.append(leg)
    if v0 - sum(b.volume for b in bodies) < 0.3:
        raise RuntimeError("hip sockets removed too little")
    # hip slots: from each socket out through the bottom edge
    hw = J_SLOT_W / 2
    zs = zc - J_SLOT_FLOOR
    pl_hs = ctx.plane_at_z("%g mm" % zs, "hip_slot_plane")
    sk_hs = fixed_sketch(
        ctx, pl_hs, "hip_slots", zs * MM,
        polys=[[(sx * hip_x - hw, hip_y - 14.0), (sx * hip_x + hw, hip_y - 14.0),
                (sx * hip_x + hw, hip_y), (sx * hip_x - hw, hip_y)]
               for sx in (1, -1)])
    cut_some(ctx, ctx.all_profiles(sk_hs), "%g mm" % (face_z - zs + 4.0),
             bodies, "hip_slots", 0.05)
    # The slot is only neck-wide (4.8) around the ball, which is what
    # retains it. With the hip at mid thickness the 6.2 mm shaft also
    # travels through the body on its way down (measured: 2.8 mm3 clash
    # at 30 deg), so the slot widens to shaft width (a) everywhere above
    # the socket lip and (b) at every height beyond the socket wall.
    hs = J_ROD_R + 0.4
    pl_ht = ctx.plane_at_z("%g mm" % (zc + J_LIP), "hip_tab_plane")
    sk_wa = fixed_sketch(
        ctx, pl_ht, "shaft_slots_upper", (zc + J_LIP) * MM,
        polys=[[(sx * hip_x - hs, hip_y - 14.0), (sx * hip_x + hs, hip_y - 14.0),
                (sx * hip_x + hs, hip_y), (sx * hip_x - hs, hip_y)]
               for sx in (1, -1)])
    cut_some(ctx, ctx.all_profiles(sk_wa),
             "%g mm" % (face_z - zc - J_LIP + 4.0), bodies,
             "shaft_slots_upper", 0.02)
    y_out = hip_y - J_CAV_R - 0.3
    sk_wb = fixed_sketch(
        ctx, pl_hs, "shaft_slots_outer", zs * MM,
        polys=[[(sx * hip_x - hs, hip_y - 14.0), (sx * hip_x + hs, hip_y - 14.0),
                (sx * hip_x + hs, y_out), (sx * hip_x - hs, y_out)]
               for sx in (1, -1)])
    cut_some(ctx, ctx.all_profiles(sk_wb), "%g mm" % (face_z - zs + 4.0),
             bodies, "shaft_slots_outer", 0.001)   # custard: only 2.8 mm3
    # Groove for the lowest scaffold strut. Print 2026-12-01: with the
    # first scaffold contact at the ball's centre height the ball had
    # 5 mm of height held by the pin alone, and one leg shifted. A 45 deg
    # strut can only reach lower by running below the slot floor, so the
    # floor gets a narrow 45 deg ramp for it, out through the bottom edge.
    if SCAFFOLD:
        y_c, z_low = j_low_contact(hip_y, zc)
        for n, sx in enumerate((1, -1)):
            adsk.doEvents()
            x = sx * hip_x
            plg = plane_at_x(ctx, "%g mm" % hip_x, "groove_plane_%d" % (n + 1),
                             x * MM)
            top = zs + 0.1
            y_in = y_c + 0.3
            z_in = z_low - 0.4
            y_out = y_in - (z_in + 1.0)
            skg = sketch_xyz(ctx, plg, "strut_groove_%d" % (n + 1),
                             [[(x, y_in, z_in), (x, y_out, -1.0),
                               (x, y_out, top), (x, y_in, top)]])
            fg = ctx.sym_cut(ctx.all_profiles(skg), "%g mm" % J_GROOVE_W,
                             bodies, min_vol_cm3=0.002)
            fg.name = "strut_groove_cut_%d" % (n + 1)
    # No tab and no ribs: printed 2026-11-30, the welded joint was stronger
    # than the leg and the legs snapped instead. The joint is left loose;
    # the scaffold holds the ball and neck through the slot (print_brace).
    print("FH jointed legs ok: leg %.3f cm3, hip z %.1f, top z %.1f"
          % (legs[0].volume, zc, z_end))
    return legs, zc, z_end


# ---- break-away print brace -------------------------------------------
# The legs print as 60 mm towers on ball joints; one tab and a tip weld
# did not hold them (printed 2026-11-22: leg wobbled). This is a
# sacrificial wall on the bed just outside the bottom edge, buttressed
# behind, with 45 deg struts up to each thigh and shin rod. Struts touch
# the rods (tangent, zero overlap) so the slicer fuses them; everything
# rises at 45 deg or steeper, nothing bridges.
BR_T = 2.0          # wall and buttress thickness (1.2 got knocked loose)
BR_PAD = (0.8, 3.0)  # bed pad thickness, margin round the footprint
BR_NIB = (0.6, 0.9)  # strut width (x), height (z)
BR_TIP = (1.2, 0.45)  # necked strut tip: length, height at the leg
BR_FOOT = 14.0      # buttress depth on the bed
BR_BITE = 0.15      # how far each strut is sunk into the leg


def plane_at_x(ctx, expr, name, x_cm):
    """YZ-parallel datum at world x = x_cm; offset sign measured (R6)."""
    for e in (expr, "-(%s)" % expr):
        adsk.doEvents()
        pin = ctx.planes.createInput()
        pin.setByOffset(ctx.root.yZConstructionPlane, ctx.cbs(e))
        pl = ctx.planes.add(pin)
        if abs(pl.geometry.origin.x - x_cm) < 1e-4:
            pl.name = name
            return pl
        pl.deleteMe()
    raise RuntimeError("no offset sign puts %s at x=%.3f" % (name, x_cm))


def sketch_xyz(ctx, plane, name, polys):
    """Fixed closed polylines given as (x, y, z) mm points on `plane`."""
    sk = ctx.root.sketches.add(plane)
    sk.name = name
    lines = sk.sketchCurves.sketchLines
    for poly in polys:
        adsk.doEvents()
        pts = [sk.modelToSketchSpace(ctx.pt(x * MM, y * MM, z * MM))
               for x, y, z in poly]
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
    if sk.profiles.count != len(polys):
        raise RuntimeError("%s: %d profiles, expected %d"
                           % (name, sk.profiles.count, len(polys)))
    return sk


def sym_join(ctx, sk, width_expr, target, name):
    v0 = target.volume
    inp = ctx.extrudes.createInput(ctx.all_profiles(sk),
                                   ctx.ops.JoinFeatureOperation)
    inp.setSymmetricExtent(ctx.cbs(width_expr), True)
    inp.participantBodies = [target]
    f = ctx.extrudes.add(inp)
    f.name = name
    if target.volume - v0 < 1e-4:
        raise RuntimeError("%s joined nothing" % name)


def print_brace(ctx, hip_x, hip_y, zc, z_end, edge_y):
    """edge_y: the biscuit's outermost bottom-edge y (mm, negative)."""
    z_top = z_end - 1.0
    yw = edge_y - 0.6
    half = hip_x + 6.0
    skw = fixed_sketch(ctx, ctx.root.xYConstructionPlane, "brace_wall", 0,
                       polys=[[(-half, yw - BR_T), (half, yw - BR_T),
                               (half, yw), (-half, yw)]])
    brace = new_bodies(ctx, ctx.all_profiles(skw), "%g mm" % z_top,
                       "print_brace")[0]
    # Where each strut meets the leg: (surface y, height). The two lowest
    # come in through the slot in the bottom edge and hold the ball at its
    # centre height and the neck just above - far lower than the shaft,
    # which only starts above the face.
    contacts = [j_low_contact(hip_y, zc),
                (hip_y - J_BALL_R, zc), (hip_y - J_NECK_R, zc + 5.0),
                (hip_y - J_ROD_R, zc + 10.5), (hip_y - J_ROD_R, zc + 17.0),
                (hip_y - J_ROD_R, z_end - 2.5)]
    gap = hip_y - J_ROD_R + BR_BITE - yw
    for n, sx in enumerate((1, -1)):
        adsk.doEvents()
        x = sx * hip_x
        pl = plane_at_x(ctx, "%g mm" % hip_x, "brace_plane_%d" % (n + 1),
                        x * MM)
        rib = [(x, yw - BR_T + 0.3, 0.0), (x, yw - BR_T - BR_FOOT, 0.0),
               (x, yw - BR_T + 0.3, z_top)]
        skr = sketch_xyz(ctx, pl, "brace_rib_%d" % (n + 1), [rib])
        sym_join(ctx, skr, "%g mm" % BR_T, brace,
                 "brace_rib_join_%d" % (n + 1))
        nibs = []
        for y_c, z0 in contacts:
            y_tip = y_c + BR_BITE
            g = y_tip - yw
            # 45 deg strut whose last BR_TIP[0] mm necks down to BR_TIP[1]
            # high, so it breaks at the leg and not in the leg
            flat = [(yw - 0.3, z0 - g - 0.3),
                    (yw - 0.3, z0 - g - 0.3 + BR_NIB[1]),
                    (y_tip - BR_TIP[0], z0 - BR_TIP[0] + BR_NIB[1]),
                    (y_tip, z0 + BR_TIP[1]),
                    (y_tip, z0)]
            # a low strut would start below the bed: clip it at z = 0
            flat = clip_rect(flat, -1e4, 0.0, 1e4, 1e4)
            nibs.append([(x, y, z) for y, z in flat])
        skn = sketch_xyz(ctx, pl, "brace_struts_%d" % (n + 1), nibs)
        sym_join(ctx, skn, "%g mm" % BR_NIB[0], brace,
                 "brace_strut_join_%d" % (n + 1))
    # Flat pad on the bed under the whole brace. Printed 2026-11-22: the
    # wall and two thin buttress edges alone did not grip the bed and the
    # brace kept being dislodged.
    m = BR_PAD[1]
    pad = [(-half - m, yw - BR_T - BR_FOOT - m), (half + m, yw - BR_T - BR_FOOT - m),
           (half + m, yw), (-half - m, yw)]
    skp = fixed_sketch(ctx, ctx.root.xYConstructionPlane, "brace_pad", 0,
                       polys=[pad])
    join_up(ctx, ctx.all_profiles(skp), "%g mm" % BR_PAD[0], brace,
            "brace_pad")
    print("FH brace pad %.0f x %.0f mm" % (2 * (half + m), BR_T + BR_FOOT + m))
    print("FH print brace ok %.3f cm3, wall y %.1f, strut reach %.1f"
          % (brace.volume, yw, gap))
    return brace


def split_brace(ctx, brace, planes):
    """Cut the scaffold into horizontal bands at the cookie's own layer
    planes, so each band can print in the filament that layer is already
    using (tan with the biscuit, jam red with the jam). Bottom to top the
    main bands are print_brace_base, print_brace_fill, print_brace (the
    top one keeps the plain name: it carries the shaft struts). The low
    struts cross the planes on their way up to the ball and neck, so each
    band can also hold loose strut pieces, named <band>_s1, _s2 ...
    Every piece is allowed to bite the legs."""
    splits = ctx.root.features.splitBodyFeatures
    pieces = [brace]
    cuts = sorted((pl.geometry.origin.z, pl) for pl in planes)
    for n, (z_cut, pl) in enumerate(cuts):
        nxt = []
        for k, b in enumerate(pieces):
            adsk.doEvents()
            bb = b.boundingBox
            if not (bb.minPoint.z < z_cut - 1e-4 and bb.maxPoint.z > z_cut + 1e-4):
                nxt.append(b)
                continue
            f = splits.add(splits.createInput(b, pl, True))
            f.name = "brace_split_%d_%d" % (n + 1, k + 1)
            nxt += [f.bodies.item(i) for i in range(f.bodies.count)]
        pieces = nxt
    band_names = ["print_brace_base", "print_brace_fill", "print_brace"]
    if len(cuts) + 1 != len(band_names):
        raise RuntimeError("brace banding expects two planes")
    bands = [[] for _ in band_names]
    for b in pieces:
        bb = b.boundingBox
        mid = (bb.minPoint.z + bb.maxPoint.z) / 2
        bands[sum(1 for z_cut, _pl in cuts if mid > z_cut)].append(b)
    out = []
    for nm, group in zip(band_names, bands):
        if not group:
            raise RuntimeError("brace band %s is empty" % nm)
        group.sort(key=lambda b: -b.volume)
        group[0].name = nm
        for i, b in enumerate(group[1:]):
            b.name = "%s_s%d" % (nm, i + 1)
        out += group
    del INTERFERENCE_ALLOWED[:]
    for b in out:
        INTERFERENCE_ALLOWED.append((b.name, "leg_1"))
        INTERFERENCE_ALLOWED.append((b.name, "leg_2"))
    print("FH brace bands: " + ", ".join(
        "%s x%d" % (nm, len(g)) for nm, g in zip(band_names, bands)))
    return out


def feet(ctx, foot_x, foot_y, hole_param="foot_hole_d", tag="", marks=0):
    """Two push-on biscuit feet with piped-cream tops. Positions in mm.
    `tag` keeps names unique when a document holds more than one pair;
    `marks` cuts that many small dimples in each sole to tell pairs
    apart once printed."""
    root = ctx.root
    skd = root.sketches.add(root.xYConstructionPlane)
    skd.name = "foot_discs" + tag
    for sx in (1, -1):
        adsk.doEvents()
        ctx.bound_circle(skd, (sx * foot_x * MM, foot_y * MM, 0), 0.9,
                         "18 mm", x_pos="%g mm" % foot_x,
                         v_pos="%g mm" % abs(foot_y))
    discs = new_bodies(ctx, ctx.all_profiles(skd), "foot_disc_h",
                       "foot_disc" + tag)
    if len(discs) != 2:
        raise RuntimeError("foot discs %d" % len(discs))
    # bevel both rims of each foot biscuit (before the cream and socket,
    # while each disc has exactly two circular edges)
    fil = root.features.filletFeatures
    for n, disc in enumerate(discs):
        adsk.doEvents()
        for z_cm, expr, nm in ((ctx.val("foot_disc_h"), "foot_fillet", "top"),
                               (0.0, "foot_fillet * 0.4", "bed")):
            adsk.doEvents()
            coll = adsk.core.ObjectCollection.create()
            for e in disc.edges:  # fusionhelper: allow R11 — collection add, not a document mutation
                bb = e.boundingBox
                if (abs(bb.maxPoint.z - z_cm) < 1e-4
                        and abs(bb.minPoint.z - z_cm) < 1e-4):
                    coll.add(e)
            if coll.count != 1:
                raise RuntimeError("foot %d %s rim edges %d"
                                   % (n + 1, nm, coll.count))
            v0 = disc.volume
            finp = fil.createInput()
            finp.edgeSetInputs.addConstantRadiusEdgeSet(
                coll, ctx.cbs(expr), True)
            ff = fil.add(finp)
            ff.name = "foot%s_%s_bevel_%d" % (tag, nm, n + 1)
            if (ff.healthState
                    != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState
                    or v0 - disc.volume < 1e-5):
                raise RuntimeError("foot %d %s bevel failed" % (n + 1, nm))
    plc = ctx.plane_at_z("foot_disc_h", "foot_cream_plane" + tag)
    zc = ctx.val("foot_disc_h")
    stars = []
    for sx in (1, -1):
        star = []
        for i in range(16):
            r = 7.5 if i % 2 == 0 else 5.8   # inside the bevelled rim
            a = math.radians(i * 22.5)
            star.append((sx * foot_x + r * math.cos(a),
                         foot_y + r * math.sin(a)))
        stars.append(star)
    skc = fixed_sketch(ctx, plc, "foot_cream_stars" + tag, zc, polys=stars)
    prism = prof_area(ctx.all_profiles(skc)) * ctx.val("foot_cream_h")
    creams = None
    for taper in ("-12 deg", "12 deg"):
        adsk.doEvents()
        f = extrude(ctx, ctx.all_profiles(skc),
                    ctx.ops.NewBodyFeatureOperation, "foot_cream_h",
                    "foot_cream_extrude" + tag, taper=taper)
        got = [f.bodies.item(i) for i in range(f.bodies.count)]
        if sum(b.volume for b in got) < 0.95 * prism:
            creams = got
            break
        f.deleteMe()
    if creams is None or len(creams) != 2:
        raise RuntimeError("foot cream taper never narrowed")
    for i, b in enumerate(creams):
        b.name = "foot_cream%s_%d" % (tag, i + 1)
    pls = ctx.plane_at_z("foot_disc_h + foot_cream_h", "foot_top_plane" + tag)
    zs = zc + ctx.val("foot_cream_h")
    sks = root.sketches.add(pls)
    sks.name = "foot_sockets" + tag
    for sx in (1, -1):
        adsk.doEvents()
        ctx.bound_circle(sks, (sx * foot_x * MM, foot_y * MM, zs), 0.325,
                         hole_param, x_pos="%g mm" % foot_x,
                         v_pos="%g mm" % abs(foot_y))
    f = ctx.sym_cut(ctx.all_profiles(sks),
                    "2 * (foot_cream_h + foot_disc_h / 2)",
                    discs + creams, min_vol_cm3=0.1)
    f.name = "foot_socket_cut" + tag
    if marks:
        dots = []
        for sx in (1, -1):
            for k in range(marks):
                dots.append((sx * foot_x - 6.0, foot_y - 1.5 + 3.0 * k, 0.8))
        skm = fixed_sketch(ctx, root.xYConstructionPlane,
                           "foot_marks" + tag, 0, circles=dots)
        v0 = sum(b.volume for b in discs)
        extrude(ctx, ctx.all_profiles(skm), ctx.ops.CutFeatureOperation,
                "0.4 mm", "foot_marks_cut" + tag, participants=discs)
        if v0 - sum(b.volume for b in discs) < 1e-5:
            raise RuntimeError("foot marks cut nothing")
    print("FH feet ok" + tag)


PR_HALF = 9.0        # present half-width, mm
PR_BAND = 1.75       # ribbon half-width
PR_RIB_T = 0.8       # ribbon thickness (inlay depth on the top and sides)


def present_feet(ctx, foot_x, foot_y):
    """Two push-on feet shaped as presents: a square box with a ribbon
    cross over the top and down all four sides, and a two-loop bow either
    side of the leg socket. Bodies are named foot_box_N, foot_ribbon_N_*,
    foot_bow_N_* (N = 1 on +X, 2 on -X) so the colour step can tell the
    two presents apart. Positions in mm."""
    root = ctx.root
    h = ctx.val("present_h")
    skb = root.sketches.add(root.xYConstructionPlane)
    skb.name = "present_boxes"
    for sx in (1, -1):
        adsk.doEvents()
        ctx.bound_rect2(skb, (sx * foot_x * MM, foot_y * MM, 0),
                        PR_HALF * MM, PR_HALF * MM,
                        u_size="%g mm" % (2 * PR_HALF),
                        v_size="%g mm" % (2 * PR_HALF),
                        u_pos=("%g mm" % (sx * foot_x), "%g mm" % PR_HALF),
                        v_pos=("%g mm" % foot_y, "%g mm" % PR_HALF))
    boxes = new_bodies(ctx, ctx.all_profiles(skb), "present_h", "foot_box")
    if len(boxes) != 2:
        raise RuntimeError("present boxes %d" % len(boxes))
    boxes.sort(key=lambda b: -(b.boundingBox.minPoint.x
                               + b.boundingBox.maxPoint.x))
    for n, b in enumerate(boxes):
        adsk.doEvents()
        b.name = "foot_box_%d" % (n + 1)
        fillet_corners(ctx, b, "1 mm", "present_corner_fillet_%d" % (n + 1))
    pl_rib = ctx.plane_at_z("present_h - %g mm" % PR_RIB_T,
                            "present_ribbon_plane")
    pl_top = ctx.plane_at_z("present_h", "present_top_plane")
    z_rib = h - PR_RIB_T * MM
    side_h = "present_h - %g mm" % PR_RIB_T
    tops = []
    for n, sx in enumerate((1, -1)):
        adsk.doEvents()
        box = boxes[n]
        cx, cy = sx * foot_x, foot_y
        a, w, t = PR_HALF, PR_BAND, PR_RIB_T
        cross = [(cx - w, cy - a), (cx + w, cy - a), (cx + w, cy - w),
                 (cx + a, cy - w), (cx + a, cy + w), (cx + w, cy + w),
                 (cx + w, cy + a), (cx - w, cy + a), (cx - w, cy + w),
                 (cx - a, cy + w), (cx - a, cy - w), (cx - w, cy - w)]
        skc = fixed_sketch(ctx, pl_rib, "present_cross_%d" % (n + 1), z_rib,
                           polys=[cross])
        cut_up(ctx, ctx.all_profiles(skc), "%g mm" % t, [box],
               "present_cross_%d" % (n + 1))
        tops += new_bodies(ctx, ctx.all_profiles(skc), "%g mm" % t,
                           "foot_ribbon_%d_top" % (n + 1))
        strips = [[(cx + a - t, cy - w), (cx + a, cy - w),
                   (cx + a, cy + w), (cx + a - t, cy + w)],
                  [(cx - a, cy - w), (cx - a + t, cy - w),
                   (cx - a + t, cy + w), (cx - a, cy + w)],
                  [(cx - w, cy + a - t), (cx + w, cy + a - t),
                   (cx + w, cy + a), (cx - w, cy + a)],
                  [(cx - w, cy - a), (cx + w, cy - a),
                   (cx + w, cy - a + t), (cx - w, cy - a + t)]]
        sks = fixed_sketch(ctx, root.xYConstructionPlane,
                           "present_side_ribbons_%d" % (n + 1), 0,
                           polys=strips)
        cut_up(ctx, ctx.all_profiles(sks), side_h, [box],
               "present_side_ribbons_%d" % (n + 1))
        new_bodies(ctx, ctx.all_profiles(sks), side_h,
                   "foot_ribbon_%d_side" % (n + 1))
        loops = []
        for s2 in (1, -1):
            loops.append([(cx + s2 * 6.0 + 2.4 * math.cos(2 * math.pi * k / 20),
                           cy + 1.8 * math.sin(2 * math.pi * k / 20))
                          for k in range(20)])
        skw = fixed_sketch(ctx, pl_top, "present_bow_%d" % (n + 1), h,
                           splines=loops)
        bows = new_bodies(ctx, ctx.all_profiles(skw), "1.5 mm",
                          "foot_bow_%d" % (n + 1))
        for k, bw in enumerate(bows):
            adsk.doEvents()
            soften_new_tops(ctx, bw, h + 0.15, {}, "0.4 mm",
                            "present_bow_round_%d_%d" % (n + 1, k + 1))
    sks = root.sketches.add(pl_top)
    sks.name = "present_sockets"
    for sx in (1, -1):
        adsk.doEvents()
        ctx.bound_circle(sks, (sx * foot_x * MM, foot_y * MM, h), 0.315,
                         "foot_hole_d", x_pos="%g mm" % foot_x,
                         v_pos="%g mm" % abs(foot_y))
    f = ctx.sym_cut(ctx.all_profiles(sks), "2 * (present_h * 0.75)",
                    boxes + tops, min_vol_cm3=0.1)
    f.name = "present_socket_cut"
    print("FH present feet ok")


def bevel_params(ctx, taper_deg=30, relief="0.8 mm"):
    up, cbs = ctx.up, ctx.cbs
    up.add("edge_fillet", cbs("1.5 mm"), "mm", "upward-facing rim bevel")
    up.add("under_fillet", cbs("0.5 mm"), "mm", "downward-facing rim bevel")
    up.add("relief_h", cbs(relief), "mm", "embossed pattern height")
    up.add("emboss_taper", cbs("%g deg" % taper_deg), "deg",
           "embossing bevel angle")


def common_params(ctx, cookie_feet=True, foot_hole="6.3 mm"):
    up, cbs = ctx.up, ctx.cbs
    up.add("inlay_d", cbs("0.6 mm"), "mm", "colour inlay depth")
    # PRINT-PROVEN 2026-11-22: 6.3 is the push fit on the 6.2 mm leg end
    # (6.5 and 6.4 printed loose). Live parameter.
    up.add("foot_hole_d", cbs(foot_hole), "mm",
           "foot socket dia (leg end is 6.2)")
    up.add("face_sink", cbs("1.2 mm"), "mm",
           "eyes and smile recessed below the face")
    if cookie_feet:
        up.add("foot_fillet", cbs("1.2 mm"), "mm", "foot biscuit rim bevel")
        up.add("foot_disc_h", cbs("6 mm"), "mm", "foot biscuit height")
        up.add("foot_cream_h", cbs("7 mm"), "mm", "foot cream height")
