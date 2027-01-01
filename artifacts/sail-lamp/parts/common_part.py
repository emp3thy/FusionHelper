import adsk.core
import adsk.fusion
import json
import math
from fusionhelper.buildkit import *

# Build helpers shared by the sail lamp's parts. This file and one
# <part>_part.py are pasted after the generated tables by make_sail_lamp.py;
# edit them here, never in a generated *_author.py.

OVERHANG_LIMIT = -0.7075     # a face normal below this in z is past 45 degrees
SMALL_BORE_CM = 0.25         # bores this small bridge themselves
WHITE = ("Fusion Appearance Library", "Plastic - Matte (White)", "sail_lamp_white")
HEALTHY = (adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState,
           adsk.fusion.FeatureHealthStates.WarningFeatureHealthState)


def add_params(ctx, params):
    """Add the parameter table. Stops before adding anything when the
    document is not empty, so a stale document is never built into."""
    if ctx.root.bRepBodies.count or ctx.root.sketches.count:
        raise RuntimeError("document already holds geometry; document not clean")
    for name, _expr, _unit, _note in params:
        if ctx.up.itemByName(name) is not None:
            raise RuntimeError("parameter %s already exists; document not clean" % name)
    for name, expr, unit, note in params:
        adsk.doEvents()
        ctx.up.add(name, ctx.cbs(expr), unit, note)


def ev_cm(ctx, expr):
    """Value of a length expression in Fusion's internal centimetres."""
    return ctx.des.unitsManager.evaluateExpression(expr, "mm")


def mm3(body):
    return body.volume * 1000.0


def bbox_mm(body):
    bb = body.boundingBox
    return (10 * (bb.maxPoint.x - bb.minPoint.x),
            10 * (bb.maxPoint.y - bb.minPoint.y),
            10 * (bb.maxPoint.z - bb.minPoint.z))


def expect_close(name, got, want, rel):
    if abs(got - want) > rel * abs(want):
        raise RuntimeError("FH check %s: got %.3f want %.3f" % (name, got, want))
    print("FH %s: %.2f (want %.2f, %+.3f%%)" % (name, got, want, 100 * (got - want) / want))


def fine_mm3(body):
    """Volume by Fusion's most exact integration. body.volume is the default
    one, good to 1% by its documentation; on the hull's shell it is 0.02% out,
    too coarse to show that a cut lost nothing or to weigh a small hole.

    Rebuild the body after the last call (prove_symmetric does): until then
    Fusion goes on giving the exact centre of mass for it and afterwards the
    default one, which the liveness sweep takes for a model not put back."""
    best = adsk.fusion.CalculationAccuracy.VeryHighCalculationAccuracy
    return body.getPhysicalProperties(best).volume * 1000.0


def expect_each(name, got, want, tol):
    print("FH %s: %s (want %s)" % (name, [round(v, 3) for v in got], [round(v, 3) for v in want]))
    if len(got) != len(want) or max(abs(a - b) for a, b in zip(got, want)) > tol:
        raise RuntimeError("FH check %s: got %s want %s within %.2f mm" % (name, got, want, tol))


def expect_bbox(name, body, want, tol_mm=0.05):
    got = bbox_mm(body)
    for g, w in zip(got, want):
        if abs(g - w) > tol_mm:
            raise RuntimeError("FH check %s bbox: got %.3f x %.3f x %.3f want %.3f x %.3f x %.3f"
                               % ((name,) + tuple(got) + tuple(want)))
    print("FH %s bbox: %.2f x %.2f x %.2f mm" % ((name,) + tuple(got)))
    return got


def expect_healthy(ctx):
    tl = ctx.des.timeline
    for i in range(tl.count):
        it = tl.item(i)
        if it.healthState not in (0, 1):
            raise RuntimeError("timeline item %s unhealthy: %s"
                               % (it.name, it.errorOrWarningMessage))


def feature_ok(ctx, f, name):
    f.name = name
    if f.healthState not in HEALTHY:
        raise RuntimeError("%s unhealthy: %s" % (name, f.errorOrWarningMessage))
    expect_healthy(ctx)
    return f


def tapered(ctx, sk, dist_expr, taper_expr, operation, participants, name):
    """Extrude a sketch up from its plane; a positive taper leans outward."""
    inp = ctx.extrudes.createInput(ctx.all_profiles(sk), operation)
    ext = adsk.fusion.DistanceExtentDefinition.create(ctx.cbs(dist_expr))
    inp.setOneSideExtent(ext, ctx.dirs.PositiveExtentDirection, ctx.cbs(taper_expr))
    if participants:
        inp.participantBodies = participants
    return feature_ok(ctx, ctx.extrudes.add(inp), name)


def rect(ctx, sk, z_cm, r):
    """One fully constrained rectangle. r = (cx, hx, cy, hy): centre and
    half-size expressions along world X and Y. Sizes and position are bound
    to those expressions by the kit."""
    cx, hx, cy, hy = r
    ctx.bound_rect2(sk, (ev_cm(ctx, cx), ev_cm(ctx, cy), z_cm),
                    ev_cm(ctx, hx), ev_cm(ctx, hy),
                    u_size="2 * ( %s )" % hx, v_size="2 * ( %s )" % hy,
                    u_pos=(cx, hx), v_pos=(cy, hy))


def rect_sketch(ctx, plane, name, z_cm, rects):
    sk = ctx.root.sketches.add(plane)
    sk.name = name
    for r in rects:
        adsk.doEvents()
        rect(ctx, sk, z_cm, r)
    if not sk.isFullyConstrained:
        raise RuntimeError("%s not fully constrained" % name)
    return sk


def fix_all(sk):
    """Pin a fixed-art sketch: every curve and every point."""
    n = 0
    for c in sk.sketchCurves:
        if not c.isFixed:
            c.isFixed = True
        n += 1
        if n % 20 == 0:
            adsk.doEvents()
    for sp in sk.sketchPoints:
        if sp.isFullyConstrained or sp.isFixed:
            continue
        sp.isFixed = True
        n += 1
        if n % 20 == 0:
            adsk.doEvents()


def art_spline(sk, points, start=None):
    """One fitted spline through model points, in mm, begun on a sketch point
    that is already there if one is given."""
    fit = adsk.core.ObjectCollection.create()
    if start:
        fit.add(start)
    for x, y, z in points:  # fusionhelper: allow R11 — collection add, not a document mutation
        fit.add(sk.modelToSketchSpace(adsk.core.Point3D.create(x * 0.1, y * 0.1, z * 0.1)))
    return sk.sketchCurves.sketchFittedSplines.add(fit)


def finish_art(sk):
    fix_all(sk)
    if sk.profiles.count != 1:
        raise RuntimeError("%s has %d profiles, want 1" % (sk.name, sk.profiles.count))
    return sk


def circles(ctx, plane, z_expr, dia, name, centres):
    """One circle on each centre: (x mm, y mm, x parameter, y parameter)."""
    sk = ctx.root.sketches.add(plane)
    sk.name = name
    z_cm = ev_cm(ctx, z_expr)
    made = [ctx.bound_circle(sk, (0.1 * x, 0.1 * y, z_cm), ctx.val(dia) / 2, dia, x_name, y_name)
            for x, y, x_name, y_name in centres]
    if not sk.isFullyConstrained:
        raise RuntimeError("%s not fully constrained" % name)
    for (x, y, _xn, _yn), circle in zip(centres, made):
        at = sk.sketchToModelSpace(circle.centerSketchPoint.geometry)
        if abs(10 * at.x - x) > 1e-3 or abs(10 * at.y - y) > 1e-3:
            raise RuntimeError("%s: a circle landed at %.3f, %.3f mm, want %.3f, %.3f"
                               % (name, 10 * at.x, 10 * at.y, x, y))
    return sk


def face_samples(face, nu=3, nv=3):
    """(point, normal) pairs sampled over a face's parametric range."""
    evl = face.evaluator
    pr = evl.parametricRange()
    lo, hi = pr.minPoint, pr.maxPoint  # pyright: ignore[reportAttributeAccessIssue]  -- runtime returns the range itself, measured (api-recipes)
    pts = []
    for i in range(nu):
        for j in range(nv):
            pts.append(adsk.core.Point2D.create(
                lo.x + (hi.x - lo.x) * (i + 0.5) / nu,
                lo.y + (hi.y - lo.y) * (j + 0.5) / nv))
    normals = evl.getNormalsAtParameters(pts)[1] or []
    points = evl.getPointsAtParameters(pts)[1] or []
    return list(zip(points, normals))


def downward_faces(body, z_min_mm, z_max_mm, nu=3, nv=3, leave_out=None):
    """Where the part would print as an overhang past 45 degrees: sampled
    points between the two heights whose normal is below OVERHANG_LIMIT in
    z. Returns (normal z, height mm) for the lowest such point of each
    face. Faces on the bed and small bores are left out, and any face that
    leave_out(face) is true for."""
    bad = []
    for f in body.faces:
        if leave_out and leave_out(f):
            continue
        bb = f.boundingBox
        if bb.maxPoint.z * 10 < z_min_mm or bb.minPoint.z * 10 > z_max_mm:
            continue
        g = f.geometry
        if isinstance(g, adsk.core.Cylinder) and g.radius <= SMALL_BORE_CM:
            continue
        worst = None
        for pt, nrm in face_samples(f, nu, nv):
            z = pt.z * 10
            if z_min_mm <= z <= z_max_mm and nrm.z < OVERHANG_LIMIT:
                if worst is None or z < worst[1]:
                    worst = (round(nrm.z, 3), round(z, 2))
        if worst is not None:
            bad.append(worst)
    return bad


def wall_along(body, start_mm, direction, through=True):
    """From a point in the open, along a direction: the distances (mm) at
    which the first wall is entered and left again. With through false only
    the first is looked for, where the far side lies beyond the search."""
    size = math.sqrt(sum(d * d for d in direction))
    outside = adsk.fusion.PointContainment.PointOutsidePointContainment

    def in_wall(t):
        p = [0.1 * (s + t * d / size) for s, d in zip(start_mm, direction)]
        return body.pointContainment(adsk.core.Point3D.create(p[0], p[1], p[2])) != outside

    def crossing(t, was):
        while in_wall(t) == was:
            t += 0.25
            if t > 100:
                raise RuntimeError("no wall edge within 100 mm of %s" % (start_mm,))
        lo, hi = t - 0.25, t
        for _ in range(16):
            mid = (lo + hi) / 2
            if in_wall(mid) == was:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    if in_wall(0.0):
        raise RuntimeError("%s is not in the open" % (start_mm,))
    enter = crossing(0.25, False)
    return enter, crossing(enter + 0.25, True) if through else None


def bores_mm(ctx, dia):
    """Every upright bore of that diameter as (x, y, height of its top) in mm,
    read from the bodies as they stand now (looked up afresh on every call)."""
    r_cm = ctx.val(dia) / 2
    return sorted(set((round(10 * face.geometry.origin.x, 4), round(10 * face.geometry.origin.y, 4),
                       round(10 * face.boundingBox.maxPoint.z, 4))
                      for body in ctx.root.bRepBodies for face in body.faces
                      if isinstance(face.geometry, adsk.core.Cylinder)
                      and abs(face.geometry.radius - r_cm) < 1e-5
                      and abs(abs(face.geometry.axis.z) - 1) < 1e-6))


def prove_symmetric(ctx, name, read_mm):
    """For a parameter that is live but that the liveness sweep cannot see,
    because it moves things apart symmetrically: step it, read the positions
    back, put it back. read_mm() gives the positions (mm), which must be the
    parameter's value either side of nought, and must look the bodies up
    afresh."""
    def rows():
        return sorted(set(round(v, 3) + 0.0 for v in read_mm()))

    at = 10 * ctx.val(name)
    p = ctx.up.itemByName(name)
    was = p.expression
    p.expression = "( %s ) + 1 mm" % was  # fusionhelper: allow R5 — nothing held is used again; read_mm looks the bodies up afresh
    adsk.doEvents()
    stepped = rows()
    p.expression = was  # fusionhelper: allow R5 — restores the value; the bodies are looked up afresh after it
    adsk.doEvents()
    restored = rows()
    if stepped != [round(-at - 1, 3), round(at + 1, 3)]:
        raise RuntimeError("%s does not move what it places: stepped to %s" % (name, stepped))
    if restored != [round(-at, 3), round(at, 3)]:
        raise RuntimeError("%s: what it places did not come back: %s" % (name, restored))
    expect_healthy(ctx)
    print("FH %s live: at %s, stepped 1 mm to %s" % (name, restored, stepped))


def prove_posts(ctx, dia):
    """Each pair of deck posts moves apart with its own spacing. dia is the
    bore on the posts' centres to read them by."""
    amid_mm = 5 * (ctx.val("post_aft_x") + ctx.val("post_fwd_x"))
    for name, fwd in (("post_aft_y", False), ("post_fwd_y", True)):
        prove_symmetric(ctx, name, lambda: [y for x, y, _top in bores_mm(ctx, dia) if (x > amid_mm) == fwd])


def appearance(ctx, lib_name, name, local):
    """The design's copy of a library appearance, or None when this Fusion
    has no such library or appearance: colour is for the eye only."""
    have = ctx.des.appearances.itemByName(local)
    if have:
        return have
    lib = ctx.app.materialLibraries.itemByName(lib_name)
    src = lib.appearances.itemByName(name) if lib else None
    if not src:
        print("FH note: no appearance %s in %s; bodies left uncoloured" % (name, lib_name))
        return None
    return ctx.des.appearances.addByCopy(src, local)


def report(name, **numbers):
    print("FH_RESULT " + json.dumps(dict(numbers, part=name), sort_keys=True))
