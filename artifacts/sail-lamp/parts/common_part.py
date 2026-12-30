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


def downward_faces(body, z_min_mm, z_max_mm, nu=3, nv=3):
    """Where the part would print as an overhang past 45 degrees: sampled
    points between the two heights whose normal is below OVERHANG_LIMIT in
    z. Returns (normal z, height mm) for the lowest such point of each
    face. Faces on the bed and small bores are left out."""
    bad = []
    for f in body.faces:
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
