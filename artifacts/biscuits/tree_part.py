

# ========================= Christmas tree ================================
# Same family as the biscuits: printed flat on its back, face up, every
# colour its own body, print-in-place legs with the neck collar, push-on
# feet. Bodies: tree (green), star (yellow, full thickness and raised),
# tinsel_* (red boa swags, raised), light_* (yellow domes), bauble_red_*,
# bauble_silver_* (domes), ink_* (eyes and smile), legs, and two
# present-shaped feet (foot_box_N, foot_ribbon_N_*, foot_bow_N_*).

TR_HALF = [(25.0, -32.0), (11.0, -8.0), (20.0, -8.0), (7.0, 12.0),
           (16.0, 12.0), (0.0, 32.0)]          # right side, bottom to apex
TR_RADII = [3.0, 2.2, 2.3, 2.2, 2.0, 2.5]       # corner radius at each (9 mm ledges)
TR_HIP = (9.0, -26.5)
TR_STAR = (0.0, 31.5, 7.5, 3.2)                 # centre x, y, outer r, inner r
# (the star must sit over the apex: at y 35 it only grazed the tree tip)
TR_TINSEL_W = 3.0
TR_TINSEL = [((-11.5, -15.0), (14.0, -19.5)),   # swag end points
             ((6.5, -1.5), (-7.5, 4.0)),
             ((-7.5, 15.0), (4.5, 20.5))]
TR_LIGHTS = [(0.0, -27.0), (-18.5, -29.0), (-2.0, -23.5), (-8.5, -12.5),
             (9.0, -13.0), (-5.5, 8.5), (5.0, 7.5), (0.0, 25.5)]
TR_LIGHT_R = 1.2
TR_RED = [(-15.6, -23.2), (11.5, -3.5), (-2.0, 21.5)]
TR_SILVER = [(17.5, -27.5), (-11.5, -2.5), (6.0, 14.5)]
TR_BAUBLE_R = 2.2
TR_EYES = [(5.5, -7.5, 1.2), (-5.5, -7.5, 1.2)]
TR_SMILE = (0.0, -8.5, 4.5, 1.3)


def tr_outline():
    right = TR_HALF
    left = [(-x, y) for x, y in right[-2::-1]]
    pts = right + left
    radii = TR_RADII + TR_RADII[-2::-1]
    # Spline sampling is load-bearing (spike_tree_part.py): straights cut
    # every 3 mm with 6-point corner arcs take a 1.0 mm rim fillet; 4 mm
    # straights failed it, and 14-point arcs failed every radius to 0.3.
    return round_poly(pts, radii, n_arc=6, seg=3.0)


def tr_star():
    cx, cy, ro, ri = TR_STAR
    pts = []
    for i in range(10):
        r = ro if i % 2 == 0 else ri
        a = math.radians(90 + 36 * i)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def tr_tinsel():
    """Three sagging, gently wavy swags as round-ended stroke outlines."""
    out = []
    for (x0, y0), (x1, y1) in TR_TINSEL:
        ln = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / ln, (x1 - x0) / ln
        if ny > 0:
            nx, ny = -nx, -ny                 # sag points down the tree
        cl = []
        n = 28
        for i in range(n + 1):
            f = i / n
            sag = 1.6 * 4 * f * (1 - f)
            wig = 0.45 * math.sin(2 * math.pi * f * ln / 9.0)
            off = sag + wig
            cl.append((x0 + (x1 - x0) * f + nx * off,
                       y0 + (y1 - y0) * f + ny * off))
        out.append(stroke_round(cl, TR_TINSEL_W))
    return out


def run(_context: str):
    app = adsk.core.Application.get()
    ctx = BuildCtx(app)
    root = ctx.root
    up, cbs = ctx.up, ctx.cbs

    up.add("tree_t", cbs("16 mm"), "mm", "tree thickness")
    up.add("tinsel_h", cbs("1.2 mm"), "mm", "tinsel height above the face")
    up.add("star_h", cbs("1.2 mm"), "mm", "star height above the face")
    up.add("present_h", cbs("12 mm"), "mm", "present (foot) height")
    common_params(ctx, cookie_feet=False)
    print("FH params added")

    t_cm = ctx.val("tree_t")
    inlay_cm = ctx.val("inlay_d")

    sk0 = fixed_sketch(ctx, root.xYConstructionPlane, "tree_outline", 0,
                       splines=[tr_outline()])
    tree = new_bodies(ctx, ctx.all_profiles(sk0), "tree_t", "tree")[0]
    # literal, not a parameter: 1.0 mm is at this outline's limit (1.2
    # fails), so a parameter here could only break the model
    fillet_rims(ctx, tree, "1 mm", "tree_face_bevel", t_cm)
    # no bed-side bevel: Fusion refuses even 0.5 mm on this spline after
    # the face bevel (ASM_BL_UNFIN_SHEET); it is the bed edge anyway
    print("FH tree %.3f" % tree.volume)

    # star: its footprint is cut out of the tree top, then the star stands
    # on the bed at full thickness plus star_h
    sks = fixed_sketch(ctx, root.xYConstructionPlane, "star_outline", 0,
                       polys=[tr_star()])
    cut_some(ctx, ctx.all_profiles(sks), "tree_t + 2 mm", [tree],
             "star_seat", 0.01)
    new_bodies(ctx, ctx.all_profiles(sks), "tree_t + star_h", "star")
    print("FH star ok")

    # tinsel boa: raised red swags with rolled-over tops
    pl_face = ctx.plane_at_z("tree_t", "tree_face_plane")
    skt = fixed_sketch(ctx, pl_face, "tinsel_swags", t_cm,
                       splines=tr_tinsel())
    tinsel = new_bodies(ctx, ctx.all_profiles(skt), "tinsel_h", "tinsel")
    z_top = t_cm + ctx.val("tinsel_h")
    for n, b in enumerate(tinsel):
        adsk.doEvents()
        soften_new_tops(ctx, b, z_top, {}, "0.4 mm",
                        "tinsel_round_%d" % (n + 1))
    print("FH tinsel ok x%d" % len(tinsel))

    # lights and baubles: spherical caps
    face_mm = t_cm / MM
    inlay_mm = inlay_cm / MM
    domes(ctx, tree, [(x, y, TR_LIGHT_R) for x, y in TR_LIGHTS], face_mm,
          inlay_mm, "light", 0.9)
    domes(ctx, tree, [(x, y, TR_BAUBLE_R) for x, y in TR_RED], face_mm,
          inlay_mm, "bauble_red", 1.4)
    domes(ctx, tree, [(x, y, TR_BAUBLE_R) for x, y in TR_SILVER], face_mm,
          inlay_mm, "bauble_silver", 1.4)
    print("FH lights and baubles ok")

    # face, sunk below the surface like the biscuits
    pl_ink = ctx.plane_at_z("tree_t - face_sink - inlay_d", "face_plane")
    zf = t_cm - ctx.val("face_sink") - inlay_cm
    sk_ink = fixed_sketch(ctx, pl_ink, "face_ink", zf,
                          polys=[smile(*TR_SMILE)], circles=TR_EYES)
    inlay(ctx, sk_ink, tree, "inlay_d", "ink", sink_expr="face_sink")
    print("FH face ok")

    _legs, zc, z_end = jointed_legs(ctx, [tree], TR_HIP[0], TR_HIP[1],
                                    face_mm)
    if SCAFFOLD:
        print_brace(ctx, TR_HIP[0], TR_HIP[1], zc, z_end, TR_HALF[0][1])
    present_feet(ctx, 12, -66)
    print("FH BUILD OK: %d bodies" % root.bRepBodies.count)
