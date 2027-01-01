"""Geometry of the sail lamp's base: the yacht hull, its deck lid and plinth.

Pure Python, no adsk. Lengths are millimetres, angles degrees.

Hull coordinates: x from the stern (0) towards the bow, y to port, z up
from the bed. The lines are the design page's (design/index.html): the deck
outline's half width `deck_half`, which closes at hull_l, a counter and a
leaning transom aft and a three-segment stem forward. The top is flat at
hull_h (the page drew a sheer line that rose to the ends), so the stem stops
short of hull_l and the bow ends in a narrow flat. Every side leans in
towards the bottom by side_lean, measured from the deck at z = hull_h.

The sail stands on the lid at (mast_x, 0). Its axis u points yaw degrees from
+x towards -y (starboard); v is square to it, +v to port.
"""
import math

from sail_geom import load_spec

# The design page's lines, which the spec does not carry.
TRANSOM_X = 8.0                  # the transom at the top
COUNTER_X = 15.0                 # the foot of the counter, on the bed
STEM_K = (0.36, 0.436, 0.551)    # stem x as a share of hull_l - hull_par
BILGE_Z = 6.0                    # height of the middle stem point; the last is wl
STEM_RISE = 7.0                  # the page drew the stem up to a point this far above hull_h
TUMBLE = 18.0                    # how much narrower the deck would be at x = 0

SLICE = 0.25
MIN_END_DEG = 45.0
MIN_PSU_SIDE = 0.75              # the lines give 0.79 aft and 0.82 forward
MIN_PSU_TOP = 5.0
MIN_LID_EDGE = 1.5               # plinth, post or hole to the lid's edge
MIN_BOLT_CLEAR = 6.0             # post's side to a boom bolt's centre
MIN_BOLT_SPARE = 0.3             # a seated deck bolt's tip to its pilot's end
MIN_BOLT_THREAD = 2.5            # how much of it is in the pilot
MIN_FIT_SIDE = 0.5               # the gland's nut or the dial's body to the side wall
MIN_FIT_APART = 1.0              # those two from each other
MIN_PILLAR_SIDE = 0.5            # a board pillar to the side wall
MIN_BOARD_SIDE = 0.8             # the controller board's corners to the cavity's side
MIN_BOARD_UNDER = 5.0            # its underside to the stem's inner slope
MIN_BOARD_POST = 1.0             # its edge to a deck post
MAX_HULL_L = 300.0


# ---- the lines -----------------------------------------------------------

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
    """The stem's corners as (x, z), from the bed to the top. Its upper part
    keeps the slope the page drew, towards a point STEM_RISE above the top at
    hull_l, and the flat top cuts it off short of that: the bow ends in a
    narrow flat, not a point."""
    fw, length, top = spec["hull_par"], spec["hull_l"], spec["hull_h"]
    low = [(fw + (length - fw) * k, z) for k, z in zip(STEM_K, (0.0, BILGE_Z, spec["wl"]))]
    x, z = low[-1]
    return low + [(x + (length - x) * (top - z) / (top + STEM_RISE - z), top)]


def profile(spec):
    """The side view as (x, z), closed and counter-clockwise: counter, flat
    bottom, stem, then the flat top back to the leaning transom. The top is
    one straight edge: a rim that rose towards the ends would print as a run
    of shallow steps (the owner's decision, 2027-01-01)."""
    return [(0.0, spec["wl"]), (COUNTER_X, 0.0)] + _stem(spec) + [(TRANSOM_X, spec["hull_h"])]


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

    foot, top = transom(spec)
    aft = TRANSOM_X * (z_aft - foot[1]) / (top[1] - foot[1]) + shift(foot, top)
    stem = _stem(spec)
    p, q = next((p, q) for p, q in zip(stem, stem[1:]) if z_fwd <= q[1])
    fwd = p[0] + (q[0] - p[0]) * (z_fwd - p[1]) / (q[1] - p[1]) - shift(p, q)
    return aft, fwd


LID_OVER = 1.0                   # the lid's drawn outline runs this far past each end
LID_SIDE_OVER = (1.0, 2.0)       # and the side view this far below and above the lid


def lid_ends(spec):
    """Where the lid ends, in the side view: x of its upright stern end, and
    of its bow end at the underside and at the top. Both stand lid_fit from
    the wall, square to it. The transom leans forward, so the stern end is
    set off its rim and left upright: an edge that followed the transom
    could not drop in. The bow end leans with the stem."""
    top, inset = spec["hull_h"], spec["hull_wall"] + spec["lid_fit"]
    aft, fwd_low = _end_walls(spec, top, top - spec["lid_t"], inset)
    return aft, fwd_low, _end_walls(spec, top, top, inset)[1]


def lid_outline(spec, up=0.0):
    """Port half of the deck lid `up` mm above its underside: the cavity at
    that height, lid_fit inside it, between the lid's two ends. The edge so
    leans with the hull's side and stands lid_fit from it at every height
    (the owner's decision, 2027-01-01). With no height it is the underside,
    which is the narrowest."""
    aft, fwd_low, fwd_top = lid_ends(spec)
    z = spec["hull_h"] - spec["lid_t"] + up
    return _half(spec, _inward(spec, z, spec["hull_wall"] + spec["lid_fit"]),
                 aft, fwd_low + (fwd_top - fwd_low) * up / spec["lid_t"], 120)


def lid_sketch_outline(spec):
    """What is drawn for the lid: its underside outline, run LID_OVER past
    both ends. It is extruded with the sides' lean and the side view then
    cuts the ends."""
    aft, _fwd_low, fwd_top = lid_ends(spec)
    z = spec["hull_h"] - spec["lid_t"]
    return _half(spec, _inward(spec, z, spec["hull_wall"] + spec["lid_fit"]),
                 aft - LID_OVER, fwd_top + LID_OVER, 120)


def lid_side_view(spec):
    """The part of the side view the lid keeps, as (x, z) with z up from its
    underside: between the upright stern end and the leaning bow end, from
    below the underside to above the top."""
    aft, fwd_low, fwd_top = lid_ends(spec)
    below, above = -LID_SIDE_OVER[0], spec["lid_t"] + LID_SIDE_OVER[1]
    run = (fwd_top - fwd_low) / spec["lid_t"]
    return [(aft, below), (fwd_low + run * below, below), (fwd_low + run * above, above), (aft, above)]


def lid_volume(spec):
    """The lid before any hole: its area at the underside, half way up and
    the top, by Simpson's rule."""
    a0, a1, a2 = (_polygon_area(_closed(lid_outline(spec, up))) for up in (0.0, spec["lid_t"] / 2, spec["lid_t"]))
    return spec["lid_t"] * (a0 + 4 * a1 + a2) / 6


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
    return [(x, side * y) for x, y in zip(spec["post_x"], spec["post_y"]) for side in (1, -1)]


def transom(spec):
    """The transom's outer face in the side view: its foot and its rim."""
    return (0.0, spec["wl"]), (TRANSOM_X, spec["hull_h"])


def transom_lean(spec):
    """How far the transom leans forward from upright, in degrees."""
    foot, rim = transom(spec)
    return math.degrees(math.atan2(rim[0] - foot[0], rim[1] - foot[1]))


def transom_holes(spec):
    """The mains lead's hole and the dial's as (y, z, diameter): centres on
    the transom's outer face, z up from the bed."""
    return {"cord": (spec["cord_y"], spec["fit_z"], spec["cord_hole_d"]),
            "dial": (spec["dial_y"], spec["fit_z"], spec["dial_hole_d"])}


def ctrl_bosses(spec):
    """Centres of the controller board's pillars, aft pair first."""
    (length, width), inset = spec["ctrl_board"], spec["ctrl_hole_in"]
    x0, y = spec["ctrl_x"], width / 2 - inset
    return [(x, side * y) for x in (x0 + inset, x0 + length - inset) for side in (1, -1)]


def _stem_inside(spec):
    """The stem's inner face in the side view, as the corners of a line that
    starts on the floor: each part hull_wall inside the outer one, square to
    it."""
    wall, stem = spec["hull_wall"], _stem(spec)
    lines = [(0.0, wall)]                                  # z = slope * x + c, the floor first
    for p, q in zip(stem, stem[1:]):
        slope = (q[1] - p[1]) / (q[0] - p[0])
        lines.append((slope, p[1] - slope * p[0] + wall * math.hypot(1.0, slope)))
    corners = []
    for (m0, c0), (m1, c1) in zip(lines, lines[1:]):
        x = (c0 - c1) / (m1 - m0)
        corners.append((x, m0 * x + c0))
    slope, c = lines[-1]
    return corners + [(spec["hull_l"], slope * spec["hull_l"] + c)]


def inner_floor(spec, x):
    """Height of the hull's inner surface on the centreline at x, forward of
    the counter: the floor, then the stem's slope."""
    line = _stem_inside(spec)
    return y_on(line, x) if x > line[0][0] else spec["hull_wall"]


def boss_volume(spec, n=200):
    """The four pillars, from the hull's inner surface up to the board."""
    r = spec["ctrl_boss_d"] / 2
    total = 0.0
    for x, _y in ctrl_bosses(spec):
        for i in range(n):
            dx = r * (2 * (i + 0.5) / n - 1)
            total += 2 * math.sqrt(r * r - dx * dx) * (2 * r / n) * (spec["ctrl_z"] - inner_floor(spec, x + dx))
    return total


def lid_holes(spec):
    """Centres of the lid's holes; the boom bolts aft first."""
    off = spec["boom_bolt_off"]
    return {"mast_bolt": to_hull(spec, spec["bolt_u"], 0.0),
            "wire": to_hull(spec, 0.0, -spec["wire_off"]),     # towards the frame's open side
            "boom_bolts": [to_hull(spec, -off, 0.0), to_hull(spec, off, 0.0)],
            "deck_pilots": posts(spec)}


def deck_bolt(spec):
    """Where a deck bolt ends up, in mm up from the bed. Its head does not stop
    at the top of the bore: it goes on up the 45 degree cone to where the cone
    is as wide as the head. spare is from its tip to the pilot's end, thread
    how much of it is in the pilot, lid_left the lid above the pilot."""
    seat = spec["deck_bore_h"] + (spec["deck_bore_d"] - spec["deck_head_d"]) / 2
    under, tip = spec["hull_h"] - spec["lid_t"], seat + spec["deck_bolt_l"]
    return {"seat": seat, "tip": tip, "spare": under + spec["deck_pilot_l"] - tip, "thread": tip - under,
            "lid_left": spec["lid_t"] - spec["deck_pilot_l"]}


def y_on(half, x):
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
    side = min(y_on(cavity, x) for x in (spec["psu_x"], spec["psu_x"] + length)) - width / 2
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
    """The widest point, which is at the top."""
    widest = 0.0
    for i in range(601):
        t = spec["hull_l"] * i / 600
        widest = max(widest, _offset_point(spec, t, _inward(spec, spec["hull_h"], 0.0))[1])
    return 2 * widest


def expect(spec):
    """Volumes and bounding boxes to check the built parts against. The lid's
    and plinth's volumes are the solids before any hole or slot."""
    side = profile(spec)
    plinth = plinth_corners(spec)
    deck = _closed(lid_outline(spec, spec["lid_t"])) + plinth           # the lid is widest and longest at its top
    return {
        "hull_outer_mm3": _outer_volume(spec),
        "lid_mm3": lid_volume(spec),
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


def _check_deck_bolts(spec):
    out, b = [], deck_bolt(spec)
    if not spec["deck_clear_d"] < spec["deck_head_d"] < spec["deck_bore_d"]:
        out.append("deck bolt's %g mm head has no seat between the %g mm hole and the %g mm bore"
                   % (spec["deck_head_d"], spec["deck_clear_d"], spec["deck_bore_d"]))
    if b["spare"] < MIN_BOLT_SPARE - 1e-6:
        out.append("deck bolt's tip is %.2f mm short of its pilot's end, under %g" % (b["spare"], MIN_BOLT_SPARE))
    if b["thread"] < MIN_BOLT_THREAD - 1e-6:
        out.append("deck bolt has %.2f mm in the pilot, under %g" % (b["thread"], MIN_BOLT_THREAD))
    return out


def _transom_fittings(spec):
    """What lies against the transom's inner face round each hole's axis, as
    points (y, z, side), side being the hull's inner half width there. The
    gland's nut is a hexagon with two flats upright, the dial's body a circle."""
    lean, wall = math.radians(transom_lean(spec)), spec["hull_wall"]
    mid = spec["fit_z"] - wall * math.sin(lean)            # the axis is square to the transom
    corner, body = spec["cord_nut_af"] / math.sqrt(3), spec["dial_body_d"] / 2

    def ring(y, r, n):
        points = []
        for k in range(n):
            a = 2 * math.pi * (k + 0.5) / n
            z = mid + r * math.sin(a) * math.cos(lean)
            x = (z - spec["wl"]) * math.tan(lean) + wall / math.cos(lean)
            points.append((y + r * math.cos(a), z, y_on(outline_at(spec, z, inset=wall, n=300), x)))
        return points

    holes = transom_holes(spec)
    return {"gland's nut": ring(holes["cord"][0], corner, 6), "dial's body": ring(holes["dial"][0], body, 72)}


def transom_clearance(spec):
    """Gap across the hull from each fitting to the side wall, at whichever of
    its points is nearest, and between the two fittings."""
    gaps = dict((name, min(side - abs(y) for y, _z, side in points))
                for name, points in _transom_fittings(spec).items())
    gaps["apart"] = abs(spec["dial_y"] - spec["cord_y"]) - (spec["cord_nut_af"] + spec["dial_body_d"]) / 2
    return gaps


def _check_transom(spec):
    out = []
    lean, wall, lid = math.radians(transom_lean(spec)), spec["hull_wall"], spec["hull_h"] - spec["lid_t"]
    gaps = transom_clearance(spec)
    for name, points in _transom_fittings(spec).items():
        if gaps[name] < MIN_FIT_SIDE:
            out.append("%s is %.2f mm from the side wall, under %g" % (name, gaps[name], MIN_FIT_SIDE))
        top, low = max(z for _y, z, _side in points), min(z for _y, z, _side in points)
        if top > lid:
            out.append("%s reaches %.1f mm up, past the lid's underside at %g" % (name, top, lid))
        # the counter's inner face, met where that point of the transom's is
        x_low = (low - spec["wl"]) * math.tan(lean) + wall / math.cos(lean)
        counter = spec["wl"] * (1 - x_low / COUNTER_X) + wall * math.hypot(1.0, spec["wl"] / COUNTER_X)
        if low < counter:
            out.append("%s reaches %.1f mm down, into the counter at %.1f" % (name, low, counter))
    if gaps["apart"] < MIN_FIT_APART:
        out.append("dial's body is %.2f mm from the gland's nut, under %g" % (gaps["apart"], MIN_FIT_APART))
    return out


def pillar_clearance(spec, x, y):
    """Gap from a pillar's side to the hull's side wall. The wall leans out
    going up, so it is nearest at the pillar's foot; every point of the foot
    on that side is tried, at the height where it stands."""
    r, near = spec["ctrl_boss_d"] / 2, math.inf
    for k in range(37):
        a = math.pi * k / 36
        px, py = x + r * math.cos(a), abs(y) + r * math.sin(a)
        cavity = _closed(outline_at(spec, inner_floor(spec, px), inset=spec["hull_wall"], n=200))
        near = min(near, _edge_room(cavity, (px, py)))
    return near


def _check_pillars(spec):
    out = []
    for x, y in ctrl_bosses(spec):
        room = pillar_clearance(spec, x, y)
        if room < MIN_PILLAR_SIDE:
            out.append("pillar at (%g, %g) is %.2f mm from the side wall, under %g" % (x, y, room, MIN_PILLAR_SIDE))
    return out


def _check_board(spec):
    out = []
    length, width = spec["ctrl_board"]
    x0, x1, half, z = spec["ctrl_x"], spec["ctrl_x"] + length, width / 2, spec["ctrl_z"]
    cavity = _closed(outline_at(spec, z, inset=spec["hull_wall"], n=1000))
    room = min(_edge_room(cavity, (x, y)) for x in (x0, x1) for y in (half, -half))
    if room < MIN_BOARD_SIDE:
        out.append("controller board's corner is %.2f mm inside the hull, under %g" % (room, MIN_BOARD_SIDE))
    under = z - inner_floor(spec, x1)
    if under < MIN_BOARD_UNDER:
        out.append("controller board is %.1f mm above the stem's inner slope, under %g" % (under, MIN_BOARD_UNDER))
    for x, y in posts(spec):
        gap = math.hypot(max(x0 - x, x - x1, 0.0), max(abs(y) - half, 0.0)) - spec["post_d"] / 2
        if gap < MIN_BOARD_POST:
            out.append("controller board is %.1f mm from the post at (%g, %g), under %g"
                       % (gap, x, y, MIN_BOARD_POST))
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
    out += _check_lid(spec) + _check_deck_bolts(spec) + _check_transom(spec) + _check_board(spec) + _check_pillars(spec)
    if spec["hull_l"] > MAX_HULL_L:
        out.append("hull is %g mm long, more than the %g the bed takes" % (spec["hull_l"], MAX_HULL_L))
    return out
