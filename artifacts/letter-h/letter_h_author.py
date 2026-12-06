"""Standing letter H - a desk present for a developer promoted from grade I
to grade H.

The idea: a slab-serif "I" turned a quarter turn IS an "H". Stood on its two
legs the block reads H; laid on one leg it reads I (the two legs become the
serifs, the crossbar becomes the stem). So the crossbar is centred, and both
resting poses are stable.

Built lying on its back, which is also the print orientation: the H outline
on the XY plane, extruded up by `depth`. Nothing overhangs; the bed-side rim
is a 45 degree chamfer.

Features, in order:
  1. three constrained rectangles (two legs + crossbar) in one sketch,
     every dimension bound to a user parameter
  2. one extrude, new body
  3. `corner_r` fillet on the twelve edges that run through the thickness
  4. `edge_ch` chamfer round the front and back face rims

Each step is checked against a closed-form volume, so a feature that
returns success but does nothing (or the wrong thing) stops the build.

Run in an EMPTY document. `check_letter_h.py` next to this file reads the
PARAMS table below and reports stability, mass and a preview offline.
"""
import math

import adsk.core
import adsk.fusion

from fusionhelper.buildkit import BuildCtx

FH_ATTEMPT = 1
FH_OPTS = {
    "liveness_budget_s": 120,   # seven parameters: cover every one
    "max_bodies": 2,
}
INTERFERENCE_ALLOWED = []
CLEARANCES = []
EXPECT_DEAD = []

# ---- parameter table (mm) ----------------------------------------------
# name, value, comment. Constraints the geometry relies on:
#   letter_w > 2 * leg_w            (there is a counter between the legs)
#   bar_t < letter_h - 4 * corner_r (fillets fit above and below the bar)
#   corner_r < leg_w / 2
#   edge_ch < corner_r              (chamfer does not consume a fillet)
PARAMS = (
    ("letter_h", 100.0, "height of the H when standing"),
    ("letter_w", 72.0, "overall width of the H"),
    ("leg_w", 16.0, "width of each leg (the serifs of the I)"),
    ("bar_t", 16.0, "crossbar thickness (the stem of the I)"),
    ("depth", 30.0, "front-to-back thickness; sets how hard it is to tip"),
    ("corner_r", 2.0, "round on the edges running through the thickness"),
    ("edge_ch", 1.0, "chamfer round the front and back faces"),
)

VOLUME_TOL = 0.02       # relative, per feature
MM = 0.1                # the API works in cm


def _p(name):
    for n, v, _ in PARAMS:
        if n == name:
            return v
    raise KeyError(name)


def outline_area_mm2():
    """Sharp-cornered H outline: two legs plus the bar between them."""
    return (2 * _p("leg_w") * _p("letter_h")
            + _p("bar_t") * (_p("letter_w") - 2 * _p("leg_w")))


def outline_perimeter_mm():
    """Sharp-cornered H outline."""
    return 2 * _p("letter_w") + 4 * _p("letter_h") - 2 * _p("bar_t")


def fillet_removed_mm3():
    """Eight convex corners lose (1 - pi/4) r^2 each, four concave ones
    gain the same, through the full depth."""
    return 4 * (1 - math.pi / 4) * _p("corner_r") ** 2 * _p("depth")


def chamfer_removed_mm3():
    """Both face rims. For a closed outline whose corners are all rounded
    at a radius >= c, a strip of width s has area P*s - pi*s^2, so one
    chamfer removes P*c^2/2 - pi*c^3/3."""
    r, c = _p("corner_r"), _p("edge_ch")
    perim = outline_perimeter_mm() - 12 * (2 - math.pi / 2) * r
    return 2 * (perim * c * c / 2 - math.pi * c ** 3 / 3)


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


def run(_context: str):
    app = adsk.core.Application.get()
    ctx = BuildCtx(app)
    root, up, cbs = ctx.root, ctx.up, ctx.cbs

    if root.bRepBodies.count or up.count:
        raise RuntimeError("letter H: run in an empty document "
                           "(%d bodies, %d user parameters present)"
                           % (root.bRepBodies.count, up.count))
    for name, value, comment in PARAMS:
        adsk.doEvents()
        up.add(name, cbs("%g mm" % value), "mm", comment)

    # ---- 1. outline: legs and crossbar, centred on the origin ----------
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
    area = 0.0
    for pr in sk.profiles:
        area += pr.areaProperties().area                  # cm2
    want_area = outline_area_mm2() / 100.0
    print("FH letter H: outline %d regions, area %.4f cm2 (expected %.4f)"
          % (sk.profiles.count, area, want_area))
    if abs(area - want_area) / want_area > 0.001:
        raise RuntimeError("outline area %.4f cm2, expected %.4f"
                           % (area, want_area))

    # ---- 2. extrude up from the bed ------------------------------------
    depth_cm = ctx.val("depth")

    def sits_on_bed(b):
        bb = b.boundingBox
        return (abs(bb.minPoint.z) < 1e-4
                and abs(bb.maxPoint.z - depth_cm) < 1e-4)

    ext, body = ctx.checked_newbody(ctx.all_profiles(sk), "depth",
                                    sits_on_bed, "h_up")
    ext.name = "h_extrude"
    if ext.bodies.count != 1:
        raise RuntimeError("extrude made %d bodies" % ext.bodies.count)
    body.name = "letter_h"
    v_block = body.volume
    _check("block", v_block, outline_area_mm2() * _p("depth"))

    # ---- 3. round the through-thickness edges --------------------------
    coll = adsk.core.ObjectCollection.create()
    for e in body.edges:  # fusionhelper: allow R11 — collection add, not a document mutation
        bb = e.boundingBox
        if (bb.maxPoint.z - bb.minPoint.z > 0.5 * depth_cm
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
    v_round = body.volume
    _check("corner fillet removed", v_block - v_round, fillet_removed_mm3())

    # ---- 4. chamfer both face rims -------------------------------------
    rim = adsk.core.ObjectCollection.create()
    for e in body.edges:  # fusionhelper: allow R11 — collection add, not a document mutation
        bb = e.boundingBox
        flat = abs(bb.maxPoint.z - bb.minPoint.z) < 1e-4
        if flat and (abs(bb.minPoint.z) < 1e-4
                     or abs(bb.minPoint.z - depth_cm) < 1e-4):
            rim.add(e)
    if rim.count != 48:     # 12 lines + 12 arcs per face
        raise RuntimeError("rim chamfer: %d edges, expected 48" % rim.count)
    chamfers = root.features.chamferFeatures
    cinp = chamfers.createInput2()
    cinp.chamferEdgeSets.addEqualDistanceChamferEdgeSet(
        rim, cbs("edge_ch"), True)
    cf = chamfers.add(cinp)
    cf.name = "h_rim_chamfer"
    _healthy(cf, "rim chamfer")
    _check("rim chamfer removed", v_round - body.volume,
           chamfer_removed_mm3())

    # ---- envelope ------------------------------------------------------
    bb = body.boundingBox
    size = (10 * (bb.maxPoint.x - bb.minPoint.x),
            10 * (bb.maxPoint.y - bb.minPoint.y),
            10 * (bb.maxPoint.z - bb.minPoint.z))
    want = (_p("letter_w"), _p("letter_h"), _p("depth"))
    print("FH letter H: bbox %.2f x %.2f x %.2f mm, volume %.3f cm3"
          % (size + (body.volume,)))
    for got, exp in zip(size, want):
        if abs(got - exp) > 0.01:
            raise RuntimeError("bbox %s mm, expected %s" % (size, want))
    if root.bRepBodies.count != 1:
        raise RuntimeError("%d bodies, expected 1" % root.bRepBodies.count)
    print("FH letter H: done")
