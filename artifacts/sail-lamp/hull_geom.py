"""Geometry of the sail lamp's base: the yacht hull, its deck lid and plinth.

Pure Python, no adsk. Lengths are millimetres, angles degrees.

Hull coordinates: x from the stern (0) to the bow (hull_l), y to port, z up
from the bed. The lines are the design page's (design/index.html): the deck
outline's half width `deck_half`, the sheer line `sheer`, a counter and a
leaning transom aft and a three-segment stem forward. Every side leans in
towards the bottom by side_lean, measured from the deck at z = hull_h.

The sail stands on the lid at (mast_x, 0). Its axis u points yaw degrees from
+x towards -y (starboard); v is square to it, +v to port.
"""
import math

from sail_geom import load_spec

# The design page's lines, which the spec does not carry.
TRANSOM_X = 8.0                  # the transom at the sheer
COUNTER_X = 15.0                 # the foot of the counter, on the bed
STEM_K = (0.36, 0.436, 0.551)    # stem x as a share of hull_l - hull_par
BILGE_Z = 6.0                    # height of the middle stem point; the last is wl
TUMBLE = 18.0                    # how much narrower the deck would be at x = 0

SHEER_STEP = 2.0
SLICE = 0.25
MIN_END_DEG = 45.0
MIN_PSU_SIDE = 0.75              # "0.8 mm" to one figure: the lines give 0.79 aft
MIN_PSU_TOP = 5.0
MIN_LID_EDGE = 1.5               # plinth, post or hole to the lid's edge
MIN_BOLT_CLEAR = 6.0             # post's side to a boom bolt's centre
MAX_HULL_L = 300.0


# ---- the lines -----------------------------------------------------------

def sheer(spec, x):
    """Height of the top of the side at x."""
    low = spec["sheer_low"]
    if x > low:
        return spec["hull_h"] + spec["sheer_bow"] * ((x - low) / (spec["hull_l"] - low)) ** 2
    return spec["hull_h"] + spec["sheer_stern"] * ((low - x) / low) ** 2


def deck_half(spec, x):
    """Half width of the deck outline at x (the page's d)."""
    b, mid = spec["hull_b"], spec["hull_mid"]
    if x <= mid:
        return b - TUMBLE * ((mid - x) / mid) ** 3
    return b * (1 - ((x - mid) / (spec["hull_l"] - mid)) ** 2.8)


def _deck_slope(spec, x):
    b, mid = spec["hull_b"], spec["hull_mid"]
    if x <= mid:
        return 3 * TUMBLE / mid * ((mid - x) / mid) ** 2
    run = spec["hull_l"] - mid
    return -2.8 * b / run * ((x - mid) / run) ** 1.8


def _stem(spec):
    """The stem's corners as (x, z), from the bed to the sheer at the bow."""
    fw, length = spec["hull_par"], spec["hull_l"]
    low = [(fw + (length - fw) * k, z) for k, z in zip(STEM_K, (0.0, BILGE_Z, spec["wl"]))]
    return low + [(length, sheer(spec, length))]


def profile(spec):
    """The side view as (x, z), closed and counter-clockwise: counter, flat
    bottom, stem, then the sheer line back to the leaning transom."""
    length = spec["hull_l"]
    n = math.ceil((length - TRANSOM_X) / SHEER_STEP)
    xs = [length - (length - TRANSOM_X) * i / n for i in range(1, n + 1)]
    return ([(0.0, spec["wl"]), (COUNTER_X, 0.0)] + _stem(spec)
            + [(x, sheer(spec, x)) for x in xs])


# ---- sections ------------------------------------------------------------

def _inward(spec, z, inset):
    """How far the outline at height z lies inside the deck outline."""
    return (spec["hull_h"] - z) * math.tan(math.radians(spec["side_lean"])) + inset


def _offset_point(spec, t, off):
    """The deck outline's point at t, moved `off` inward along its normal."""
    s = _deck_slope(spec, t)
    n = math.hypot(1.0, s)
    return t + off * s / n, deck_half(spec, t) - off / n


def _bisect(below, lo, hi):
    for _ in range(60):
        mid = (lo + hi) / 2
        if below(mid):
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _t_at_x(spec, x, off):
    return _bisect(lambda t: _offset_point(spec, t, off)[0] < x, -60.0, spec["hull_l"] + 60.0)


def _half(spec, off, x_aft, x_fwd, n):
    """n points of the offset half outline from x_aft to x_fwd, or to the
    centreline if x_fwd is None."""
    t0 = _t_at_x(spec, x_aft, off)
    if x_fwd is None:
        t1 = _bisect(lambda t: _offset_point(spec, t, off)[1] > 0,
                     spec["hull_mid"], spec["hull_l"] + 60.0)
    else:
        t1 = _t_at_x(spec, x_fwd, off)
    pts = [_offset_point(spec, t0 + (t1 - t0) * i / (n - 1), off) for i in range(n)]
    if x_fwd is None:
        pts[-1] = (pts[-1][0], 0.0)
    return pts


def outline_at(spec, z, inset=0.0, n=120):
    """Port half of the outer section at height z, before the profile cuts it:
    from the stern end (x = 0) to the bow point on the centreline. `inset`
    moves it inward, for the wall or the lid's fit."""
    return _half(spec, _inward(spec, z, inset), 0.0, None, n)


def _end_walls(spec, z_aft, z_fwd, inset):
    """x of the lines `inset` inside the transom (at height z_aft) and the
    stem (at height z_fwd), both inset square to their faces."""
    def shift(p, q):
        return inset * math.hypot(q[0] - p[0], q[1] - p[1]) / abs(q[1] - p[1])

    foot, top = (0.0, spec["wl"]), (TRANSOM_X, sheer(spec, TRANSOM_X))
    aft = TRANSOM_X * (z_aft - foot[1]) / (top[1] - foot[1]) + shift(foot, top)
    stem = _stem(spec)
    p, q = next((p, q) for p, q in zip(stem, stem[1:]) if z_fwd <= q[1])
    fwd = p[0] + (q[0] - p[0]) * (z_fwd - p[1]) / (q[1] - p[1]) - shift(p, q)
    return aft, fwd


def lid_outline(spec):
    """Port half of the deck lid: the cavity at the lid's underside, lid_fit
    inside it, ending lid_fit short of the transom and stem walls. The transom
    leans forward, so aft it clears the wall as far as the rim and the lid can
    drop straight in; the stem is tightest at the underside."""
    z = spec["hull_h"] - spec["lid_t"]
    aft, fwd = _end_walls(spec, sheer(spec, TRANSOM_X), z, spec["hull_wall"])
    return _half(spec, _inward(spec, z, spec["hull_wall"] + spec["lid_fit"]),
                 aft + spec["lid_fit"], fwd - spec["lid_fit"], 120)


# ---- what stands on and in the hull ---------------------------------------

def sail_axis(spec):
    """Unit vectors of the sail's u and v in hull coordinates."""
    a = math.radians(spec["yaw"])
    return (math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a))


def to_hull(spec, u, v):
    (ux, uy), (vx, vy) = sail_axis(spec)
    return spec["mast_x"] + u * ux + v * vx, u * uy + v * vy


def plinth_corners(spec):
    u0, u1 = -spec["plinth_aft"], spec["plinth_l"] - spec["plinth_aft"]
    w = spec["plinth_w"] / 2
    return [to_hull(spec, u, v) for u, v in ((u0, -w), (u1, -w), (u1, w), (u0, w))]


def posts(spec):
    return [(x, y) for x in spec["post_x"] for y in (spec["post_y"], -spec["post_y"])]


def lid_holes(spec):
    """Centres of the lid's holes; the boom bolts aft first."""
    off = spec["boom_bolt_off"]
    return {"mast_bolt": to_hull(spec, spec["bolt_u"], 0.0),
            "wire": to_hull(spec, 0.0, -spec["wire_off"]),     # towards the frame's open side
            "boom_bolts": [to_hull(spec, -off, 0.0), to_hull(spec, off, 0.0)],
            "deck_pilots": posts(spec)}


def _y_on(half, x):
    """Half width of a sampled outline at x, zero off its ends."""
    for (x0, y0), (x1, y1) in zip(half, half[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return 0.0


def psu_clearance(spec):
    """Gap from the supply to the wall at its lower corners (the worse end),
    and from its top to the lid's underside."""
    length, width, height = spec["psu"]
    z = spec["hull_wall"] + spec["plate_t"]
    cavity = outline_at(spec, z, inset=spec["hull_wall"], n=1000)
    side = min(_y_on(cavity, x) for x in (spec["psu_x"], spec["psu_x"] + length)) - width / 2
    return {"side": side, "top": spec["hull_h"] - spec["lid_t"] - (z + height)}


# ---- expected values -----------------------------------------------------

def _spans(poly, z):
    """The x intervals of a closed (x, z) polygon at height z."""
    xs = sorted(x0 + (x1 - x0) * (z - z0) / (z1 - z0)
                for (x0, z0), (x1, z1) in zip(poly, poly[1:] + poly[:1])
                if (z0 <= z) != (z1 <= z))
    return list(zip(xs[::2], xs[1::2]))


def _area_between(half, a, b):
    """Area under the half outline from x = a to x = b."""
    total = 0.0
    for (x0, y0), (x1, y1) in zip(half, half[1:]):
        lo, hi = max(a, x0), min(b, x1)
        if hi > lo:
            mid_y = y0 + (y1 - y0) * ((lo + hi) / 2 - x0) / (x1 - x0)
            total += (hi - lo) * mid_y
    return total


def _outer_volume(spec):
    """The solid hull before chamfer and shell, by horizontal slices."""
    side = profile(spec)
    total, z = 0.0, 0.0
    top = max(h for _, h in side)
    while z < top:
        dz = min(SLICE, top - z)
        half = outline_at(spec, z + dz / 2, n=400)
        total += dz * 2 * sum(_area_between(half, a, b) for a, b in _spans(side, z + dz / 2))
        z += dz
    return total


def _closed(half):
    """A port half outline and its mirror, as one polygon."""
    return half + [(x, -y) for x, y in reversed(half)]


def _polygon_area(poly):
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]))) / 2


def _hull_width(spec):
    """The widest point, which is on the sheer."""
    widest = 0.0
    for i in range(601):
        t = spec["hull_l"] * i / 600
        widest = max(widest, _offset_point(spec, t, _inward(spec, sheer(spec, t), 0.0))[1])
    return 2 * widest


def expect(spec):
    """Volumes and bounding boxes to check the built parts against. The lid's
    and plinth's volumes are the solids before any hole or slot."""
    side = profile(spec)
    lid, plinth = lid_outline(spec), plinth_corners(spec)
    deck = _closed(lid) + plinth
    return {
        "hull_outer_mm3": _outer_volume(spec),
        "lid_mm3": _polygon_area(_closed(lid)) * spec["lid_t"],
        "plinth_mm3": spec["plinth_l"] * spec["plinth_w"] * spec["plinth_h"],
        "hull_bbox_mm": (max(x for x, _ in side) - min(x for x, _ in side),
                         _hull_width(spec), max(z for _, z in side)),
        "deck_bbox_mm": (max(x for x, _ in deck) - min(x for x, _ in deck),
                         max(y for _, y in deck) - min(y for _, y in deck),
                         spec["lid_t"] + spec["plinth_h"]),
    }


# ---- checks --------------------------------------------------------------

def _edge_room(poly, p):
    """Distance from p to the polygon's edge, negative outside it."""
    px, py = p
    inside, near = False, math.inf
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / (dx * dx + dy * dy or 1.0)))
        near = min(near, math.hypot(px - x0 - t * dx, py - y0 - t * dy))
        if (y0 > py) != (y1 > py) and px < x0 + dx * (py - y0) / dy:
            inside = not inside
    return near if inside else -near


def _check_ends(spec):
    out = []
    ends = [("counter", (0.0, spec["wl"]), (COUNTER_X, 0.0))]
    stem = _stem(spec)
    ends += [("stem", p, q) for p, q in zip(stem, stem[1:])]
    for name, p, q in ends:
        deg = math.degrees(math.atan2(abs(q[1] - p[1]), abs(q[0] - p[0])))
        if deg < MIN_END_DEG - 1e-6:
            out.append("%s rises at %.1f degrees, shallower than 45, above z = %g"
                       % (name, deg, min(p[1], q[1])))
    return out


def _check_lid(spec):
    out = []
    lid = _closed(lid_outline(spec))
    holes = lid_holes(spec)
    wu, wv = spec["wire_hole"]
    wire = [to_hull(spec, su * wu / 2, sv * wv / 2 - spec["wire_off"])
            for su in (-1, 1) for sv in (-1, 1)]
    items = [("plinth corner", p, 0.0) for p in plinth_corners(spec)]
    items += [("post", p, spec["post_d"] / 2) for p in posts(spec)]
    items += [("mast bolt hole", holes["mast_bolt"], spec["deck_clear_d"] / 2)]
    items += [("boom bolt hole", p, spec["deck_clear_d"] / 2) for p in holes["boom_bolts"]]
    items += [("deck pilot hole", p, spec["deck_pilot_d"] / 2) for p in holes["deck_pilots"]]
    items += [("wire hole", p, 0.0) for p in wire]
    for name, (x, y), r in items:
        room = _edge_room(lid, (x, y)) - r
        if room < MIN_LID_EDGE:
            out.append("%s at (%.1f, %.1f) is %.1f mm inside the lid's edge, under %g"
                       % (name, x, y, room, MIN_LID_EDGE))
    r = spec["post_d"] / 2
    bay_end, bay_half = spec["psu_x"] + spec["psu"][0], spec["psu"][1] / 2
    for x, y in posts(spec):
        dx = max(spec["psu_x"] - x, x - bay_end, 0.0)
        dy = max(abs(y) - bay_half, 0.0)
        if math.hypot(dx, dy) < r:
            out.append("post at (%g, %g) stands in the supply bay" % (x, y))
        for bx, by in holes["boom_bolts"]:
            if math.hypot(x - bx, y - by) - r < MIN_BOLT_CLEAR:
                out.append("post at (%g, %g) is within %g mm of a boom bolt"
                           % (x, y, MIN_BOLT_CLEAR))
    return out


def check(spec):
    """What stops the base being built; empty when nothing does."""
    out = _check_ends(spec)
    gap = psu_clearance(spec)
    if gap["side"] < MIN_PSU_SIDE:
        out.append("supply is %.2f mm from the wall at a lower corner, under %g"
                   % (gap["side"], MIN_PSU_SIDE))
    if gap["top"] < MIN_PSU_TOP:
        out.append("supply is %.1f mm under the lid, under %g" % (gap["top"], MIN_PSU_TOP))
    out += _check_lid(spec)
    if spec["hull_l"] > MAX_HULL_L:
        out.append("hull is %g mm long, more than the %g the bed takes" % (spec["hull_l"], MAX_HULL_L))
    return out
