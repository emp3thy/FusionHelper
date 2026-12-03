

# SPIKE (probe, not a part build): largest face-rim fillet the tree
# outline accepts, for two corner samplings and two concave radii. Run
# in an empty document, then undo.

def run(_context: str):
    app = adsk.core.Application.get()
    ctx = BuildCtx(app)
    root = ctx.root
    fil = root.features.filletFeatures
    right = TR_HALF
    left = [(-x, y) for x, y in right[-2::-1]]
    pts = right + left
    healthy = adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState
    k = 0
    for label, radii_half, n_arc in (
            ("as-built", TR_RADII, 6),
            ("dense", TR_RADII, 14),
            ("bigger-concave", [3.0, 2.4, 2.0, 2.4, 1.8, 2.5], 14)):
        k += 1
        radii = radii_half + radii_half[-2::-1]
        outline = round_poly(pts, radii, n_arc=n_arc, seg=3.0)
        dx = (k - 1) * 60.0
        sk = fixed_sketch(ctx, root.xYConstructionPlane, "spk_tree_%d" % k, 0,
                          splines=[[(x + dx, y) for x, y in outline]])
        body = new_bodies(ctx, ctx.all_profiles(sk), "16 mm", "spk_tree_%d" % k)[0]
        res = []
        for r in ("1.0 mm", "0.8 mm", "0.6 mm", "0.5 mm", "0.4 mm", "0.3 mm"):
            adsk.doEvents()
            coll = adsk.core.ObjectCollection.create()
            for e in body.edges:
                bb = e.boundingBox
                if abs(bb.maxPoint.z - 1.6) < 1e-4 and abs(bb.minPoint.z - 1.6) < 1e-4:
                    coll.add(e)
            inp = fil.createInput()
            inp.edgeSetInputs.addConstantRadiusEdgeSet(coll, ctx.cbs(r), True)
            try:
                f = fil.add(inp)
            except RuntimeError:
                res.append(r + " FAIL")
                continue
            ok = f.healthState == healthy
            f.deleteMe()
            res.append(r + (" ok" if ok else " unhealthy"))
            if ok:
                break
        print("FH_RESULT %s (%d pts, %d rim edges): %s" % (label, len(outline), coll.count, " | ".join(res)))
