"""Sail lamp geometry: every number the parts share, from one spec.

Pure Python, no adsk. Lengths are millimetres, angles degrees.

Sail coordinates: u along the sail from the mast centreline (side A is -u,
side B is +u), v up from the sail's foot (the bottom of the foot rail, which
is the top of the boom), w through the depth from mid-depth. y is measured
the other way, down from the mast tip, because the outline is defined so:

    reach(y) = foot_w * sin(90 deg * y / span) ** curve_exp

Crossbars are numbered 1 (top arm) to `tiers`, and `tiers + 1` is the foot
rail. Crossbar i has its bottom edge at v = (tiers + 1 - i) * tier_pitch.
Side A uses arm_h and step_d, side B arm_h_b and step_d_b.
"""
import bisect
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
MIN_TIP_CLEAR = 1.2     # arm-tip corner to the hat's inner edge
MIN_SLIDE_CLEAR = 1.0   # hat to frame anywhere
MIN_WALL = 2.0          # mast wall beside the channel; arm under the step
MIN_SLOT_WALL = 0.4     # boom, between the tenon slot and the groove
MIN_PILOT_EDGE = 3.0    # pilot hole to the channel and to the tenon's edge
MIN_LIT = 15.0          # lit band between two dark bands
CHAN_OVER = 1.0         # wire channel past the first strip step
MIN_NOTCH_WALL = 6.0    # mast wall left under a wire notch, from the closed side
MIN_RUN_WALL = 1.2      # arm left below the wire groove, and between it and the strip's seat


def load_spec(path=None, overrides=None):
    spec = json.loads(Path(path or HERE / "spec.json").read_text(encoding="utf-8"))
    if overrides:
        spec.update(overrides)
    return spec


def t1_overrides():
    """The two-tier test piece: the bottom three crossbars, side B with the
    deeper step in a taller arm, a tenon 0.3 mm short of the boom's underside
    (the stub stands on the boom's top, as the frame does), and a
    hat slice cut 2 mm above side A's arm on the third crossbar from the
    bottom."""
    return {"first_row": 9, "tenon_l": 7.7, "arm_h_b": 8.5, "step_d_b": 4.0,
            "slice_v": 63.0, "mast_bolt": False}


# ---- the outline ---------------------------------------------------------

def _span(spec):
    return spec["tip_l"] + spec["tiers"] * spec["tier_pitch"]


def reach(spec, y):
    u = max(0.0, min(1.0, y / _span(spec)))
    return spec["foot_w"] * math.sin(math.pi / 2 * u) ** spec["curve_exp"]


def lean_deg(spec, y):
    """How far the outline leans from upright, y below the mast tip."""
    u = y / _span(spec)
    if u >= 1.0:
        return 0.0
    if u <= 0.0:
        return 90.0
    th = math.pi / 2 * u
    e = spec["curve_exp"]
    slope = (spec["foot_w"] * e * math.sin(th) ** (e - 1) * math.cos(th)
             * math.pi / 2 / _span(spec))
    return math.degrees(math.atan(slope))


def y_45(spec):
    """Below this y the outline leans less than 45 degrees."""
    lo, hi = 1e-6, _span(spec)
    for _ in range(80):
        mid = (lo + hi) / 2
        if lean_deg(spec, mid) > 45.0:
            lo = mid
        else:
            hi = mid
    return hi


def sail_h(spec):
    return spec["tip_l"] + spec["tiers"] * spec["tier_pitch"] + spec["arm_h"]


def _tall(spec):
    return max(spec["arm_h"], spec["arm_h_b"])


def _row(spec, i):
    n = spec["tiers"]
    y_top = spec["tip_l"] + (i - 1) * spec["tier_pitch"]
    # the taller side's top edge is higher, where the outline is narrower
    y_hi = y_top - (_tall(spec) - spec["arm_h"])
    return {"i": i, "v_bot": (n + 1 - i) * spec["tier_pitch"],
            "reach": reach(spec, y_top), "y_hi": y_hi,
            "len": reach(spec, y_hi) - spec["tip_gap"], "stepped": i >= 2}


def rows(spec):
    return [_row(spec, i) for i in range(spec["first_row"], spec["tiers"] + 2)]


def pixels_per_tier(spec):
    """Tier k is lit by the strip on the crossbar below it, k + 1."""
    return [max(1, int((_row(spec, k + 1)["reach"] - 2 * spec["margin"]) // spec["pitch"]))
            for k in range(1, spec["tiers"] + 1)]


def outline_pts(spec, n=60):
    """Right-hand curve as (u, z above the bed), from the cap corner down to
    the top of the foot rail, closer together near the cap."""
    span = _span(spec)
    top = spec["skirt"] + sail_h(spec)
    pts = []
    for j in range(n):
        y = span * (j / (n - 1)) ** 2
        pts.append((spec["mast_w"] / 2 + reach(spec, y), top - y))
    return pts


# ---- fits ----------------------------------------------------------------

# The hat's cavity, seen at the depth of the frame's faces. The hat is the
# outline extruded hat_d, its face edges rounded edge_r, hollowed by skin. A
# point of the frame at depth frame_d / 2 is inside the cavity when its
# distance square to the outline is more than the inset below: the skin
# where the faces are flat, more where the frame reaches into the edge round.

def _cavity_inset(spec):
    ri = spec["edge_r"] - spec["skin"]
    dz = spec["frame_d"] / 2 - (spec["hat_d"] / 2 - spec["edge_r"])
    if dz <= 0:
        return spec["skin"]
    if dz >= ri:
        return math.inf
    return spec["edge_r"] - math.sqrt(ri * ri - dz * dz)


def _outline_curve(spec, n=1500):
    """The right-hand outline as (u from the mast centreline, y below the
    hat's outer top), from the cap corner down, closer together near the cap."""
    span = _span(spec)
    ys = [span * (j / n) ** 2 for j in range(n + 1)]
    return [spec["mast_w"] / 2 + reach(spec, y) for y in ys], ys


def _outline_distance(curve, u, y, window=12.0):
    """Shortest distance from (u, y) to the outline: the flat cap and the
    right-hand curve near the point."""
    us, ys = curve
    best = y if u <= us[0] else math.hypot(u - us[0], y)
    lo = max(1, bisect.bisect_left(ys, y - window))
    hi = min(len(ys) - 1, bisect.bisect_right(ys, y + window))
    for j in range(lo, hi + 1):
        px, py, dx, dy = us[j - 1], ys[j - 1], us[j] - us[j - 1], ys[j] - ys[j - 1]
        t = max(0.0, min(1.0, ((u - px) * dx + (y - py) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(u - px - t * dx, y - py - t * dy))
    return best


def tip_corner_clearance(spec):
    """Least gap between an arm tip's top corner and the inside of the hat,
    measured square to the hat."""
    curve, inset, hm = _outline_curve(spec), _cavity_inset(spec), spec["mast_w"] / 2
    return min(_outline_distance(curve, hm + r["len"], r["y_hi"]) - inset for r in rows(spec))


def mast_top_clearance(spec):
    """Gap between the mast's top corners and the inside of the hat's cap.
    A test stub's mast ends far below any cap."""
    if spec["first_row"] != 1:
        return math.inf
    return (_outline_distance(_outline_curve(spec), spec["mast_w"] / 2, spec["top_gap"])
            - _cavity_inset(spec))


def slide_clearance(spec):
    face = (spec["hat_d"] - spec["frame_d"]) / 2 - spec["skin"]
    return min(face, tip_corner_clearance(spec), mast_top_clearance(spec))


def _frame_top(spec):
    if spec["first_row"] == 1:
        return sail_h(spec) - spec["top_gap"]      # the mast stops short of the hat's cap
    return _row(spec, spec["first_row"])["v_bot"] + _tall(spec)


def frame_bbox(spec):
    w = 2 * (spec["mast_w"] / 2 + max(r["len"] for r in rows(spec)))
    return (round(w, 2), round(spec["tenon_l"] + _frame_top(spec), 2), spec["frame_d"])


def _hat_top(spec):
    v = spec["slice_v"] if spec.get("slice_v") is not None else sail_h(spec)
    return spec["skirt"] + v


def hat_bbox(spec):
    return (spec["mast_w"] + 2 * spec["foot_w"], spec["hat_d"], _hat_top(spec))


def band_table(spec, layer_h=0.2):
    """(z0, z1, 'dark' | 'lit') from the bed up: where the hat changes colour."""
    top = _hat_top(spec)
    sliced = spec.get("slice_v") is not None
    dark = [(0.0, spec["skirt"] + spec["band_h"])]
    for r in rows(spec):
        if r["i"] == spec["tiers"] + 1:
            continue
        z0 = spec["skirt"] + r["v_bot"]
        dark.append((z0, top if r["i"] == 1 else z0 + spec["band_h"]))
    if not sliced:
        dark.append((top - spec["head_h"], top))
    merged = []
    for z0, z1 in sorted((max(0.0, a), min(top, b)) for a, b in dark if a < top):
        if merged and z0 <= merged[-1][1] + 1e-9:
            merged[-1] = (merged[-1][0], max(merged[-1][1], z1))
        else:
            merged.append((z0, z1))
    table, z = [], 0.0
    for z0, z1 in merged:
        if z0 > z:
            table.append((z, z0, "lit"))
        table.append((z0, z1, "dark"))
        z = z1
    if z < top:
        table.append((z, top, "lit"))
    for z0 in [row[0] for row in table[1:]]:
        if abs(z0 / layer_h - round(z0 / layer_h)) > 1e-6:
            raise ValueError("colour change at %g mm is not a whole number of %g mm layers"
                             % (z0, layer_h))
    return table


# ---- the frame's rectangles and closed forms -----------------------------

def frame_rects(spec):
    """Rectangles (u0, v0, u1, v1). 'body' is extruded frame_d. 'cut' is cut
    step_w deep from the open side: the wire channel, then one strip step
    per arm, which stops at the mast's side. 'notch' is cut only notch_w
    deep and is as tall as the arm: the wires' way through the mast wall
    from each step to the channel. A step cut through the wall at full depth would leave the mast
    standing on its back lip alone. 'run' is cut run_d deep: the return wire's
    groove along each strip arm, from the mast's side to the arm's tip, and
    the wall between groove and seat over the last run_cross of the arm."""
    hm = spec["mast_w"] / 2
    body = [(-hm, 0.0, hm, _frame_top(spec)),
            (-spec["tenon_w"] / 2, -spec["tenon_l"], spec["tenon_w"] / 2, 0.0)]
    first_stepped = _row(spec, max(spec["first_row"], 2))
    # the channel runs CHAN_OVER past the first stepped crossbar's top edge,
    # so its end never lies along a strip step's edge
    cut = [(-spec["chan_w"] / 2, -spec["tenon_l"], spec["chan_w"] / 2,
            min(first_stepped["v_bot"] + _tall(spec) + CHAN_OVER, _frame_top(spec)))]
    notch, run, hc = [], [], spec["chan_w"] / 2
    for r in rows(spec):
        top_a = r["v_bot"] + spec["arm_h"]
        top_b = r["v_bot"] + spec["arm_h_b"]
        body.append((-hm - r["len"], r["v_bot"], -hm, top_a))
        body.append((hm, r["v_bot"], hm + r["len"], top_b))
        if r["stepped"]:
            cut.append((-hm - r["len"], top_a - spec["step_d"], -hm, top_a))
            cut.append((hm, top_b - spec["step_d_b"], hm + r["len"], top_b))
            # the arm's whole height: four wires cross here (5 V, ground, data in, data back)
            notch.append((-hm, r["v_bot"], -hc, top_a))
            notch.append((hc, r["v_bot"], hm, top_b))
            v0, tip = r["v_bot"] + spec["run_up"], hm + r["len"]
            v1, tip_in = v0 + spec["run_h"], tip - spec["run_cross"]
            run.append((-tip, v0, -hm, v1))
            run.append((hm, v0, tip, v1))
            run.append((-tip, v1, -tip_in, top_a - spec["step_d"]))
            run.append((tip_in, v1, tip, top_b - spec["step_d_b"]))
    return {"body": body, "cut": cut, "notch": notch, "run": run}


def rect_union_area(rects):
    xs = sorted({x for r in rects for x in (r[0], r[2])})
    ys = sorted({y for r in rects for y in (r[1], r[3])})
    area = 0.0
    for x0, x1 in zip(xs, xs[1:]):
        xm = (x0 + x1) / 2
        for y0, y1 in zip(ys, ys[1:]):
            ym = (y0 + y1) / 2
            if any(r[0] < xm < r[2] and r[1] < ym < r[3] for r in rects):
                area += (x1 - x0) * (y1 - y0)
    return area


def _outline_area_and_perimeter(spec, n=4000):
    """Area inside the hat's whole outline, and the length of its edge less
    the bottom: two curves, two straights and the cap."""
    span = _span(spec)
    area = arc = 0.0
    prev = reach(spec, 0.0)
    for j in range(1, n + 1):
        cur = reach(spec, span * j / n)
        area += (prev + cur) / 2 * span / n
        arc += math.hypot(cur - prev, span / n)
        prev = cur
    straight = spec["arm_h"] + spec["skirt"]
    full_w = spec["mast_w"] + 2 * spec["foot_w"]
    return (2 * area + spec["mast_w"] * span + full_w * straight,
            2 * arc + 2 * straight + spec["mast_w"])


def _rounded_rect_area(length, width, r):
    return length * width - (4 - math.pi) * r * r


def expect(spec):
    """Closed-form volumes the Fusion scripts check themselves against."""
    fr = frame_rects(spec)
    area, per = _outline_area_and_perimeter(spec)
    r, t, d = spec["edge_r"], spec["skin"], spec["hat_d"]
    hat_solid = area * d - 2 * (1 - math.pi / 4) * r * r * per
    mid_r = r - t / 2
    surface = (2 * (area - per * t / 2 - mid_r * per)      # the two flat faces
               + (d - 2 * r) * per                           # the flat of the edge
               + math.pi * mid_r * per)                      # the two rounds
    hat_l, c = spec["mast_w"] + 2 * spec["foot_w"], spec["groove_c"]
    ring = (_rounded_rect_area(hat_l + 2 * c, d + 2 * c, r + c)
            - _rounded_rect_area(hat_l - 2 * t - 2 * c, d - 2 * t - 2 * c, r - t - c))
    ends = (4 - math.pi) * spec["boom_r"] ** 2 * spec["boom_h"]
    groove = ring * spec["groove_d"]
    slot = (spec["tenon_w"] + 2 * spec["slot_c"]) * (spec["frame_d"] + 2 * spec["slot_c"]) * spec["boom_h"]
    pilots = 2 * math.pi * (spec["pilot_d"] / 2) ** 2 * spec["boom_pilot_l"]
    boom = spec["boom_l"] * spec["boom_w"] * spec["boom_h"] - ends - groove - slot - pilots
    return {"frame_body_mm3": rect_union_area(fr["body"]) * spec["frame_d"],
            "frame_cut_mm3": rect_union_area(fr["cut"]) * spec["step_w"],
            "frame_notch_mm3": rect_union_area(fr["notch"]) * spec["notch_w"],
            "frame_run_mm3": rect_union_area(fr["run"]) * spec["run_d"],
            "hat_solid_mm3": hat_solid,
            "hat_shell_mm3": t * surface,
            "boom_ends_mm3": ends, "boom_groove_mm3": groove,
            "boom_slot_mm3": slot, "boom_pilot_mm3": pilots,
            "boom_mm3": boom}


# ---- can it be built -----------------------------------------------------

def check(spec):
    """Messages saying what is wrong with the spec; empty when it can be built."""
    out = []
    bx, by, bz = spec["bed"]
    fw, fl, fd = frame_bbox(spec)
    if not ((fw <= bx and fl <= by) or (fw <= by and fl <= bx)) or fd > bz:
        out.append("frame %g x %g mm does not fit the bed %g x %g mm" % (fw, fl, bx, by))
    hw, hd, hh = hat_bbox(spec)
    if hw > max(bx, by) or hd > min(bx, by) or hh > bz:
        out.append("hat %g x %g x %g mm does not fit the bed %g x %g x %g mm"
                   % (hw, hd, hh, bx, by, bz))
    tip = tip_corner_clearance(spec)
    if tip < MIN_TIP_CLEAR:
        out.append("arm tip corner clears the hat's edge by only %.2f mm" % tip)
    top = mast_top_clearance(spec)
    if top < MIN_TIP_CLEAR:
        out.append("mast top clears the inside of the hat's cap by only %.2f mm" % top)
    if slide_clearance(spec) < MIN_SLIDE_CLEAR:
        out.append("hat clears the frame by only %.2f mm" % slide_clearance(spec))
    if (spec["mast_w"] - spec["chan_w"]) / 2 < MIN_WALL:
        out.append("wire channel leaves under %g mm of mast wall" % MIN_WALL)
    for side, h, s in (("A", spec["arm_h"], spec["step_d"]), ("B", spec["arm_h_b"], spec["step_d_b"])):
        if h - s < MIN_WALL:
            out.append("strip step on side %s leaves under %g mm of arm" % (side, MIN_WALL))
        if min(spec["run_up"], h - s - spec["run_up"] - spec["run_h"]) < MIN_RUN_WALL:
            out.append("wire groove on side %s leaves under %g mm of arm above or below it"
                       % (side, MIN_RUN_WALL))
    if spec["run_d"] > spec["notch_w"]:
        out.append("wire groove is deeper than the wire notch it runs into, %g mm" % spec["notch_w"])
    if spec["run_up"] + spec["run_h"] > spec["band_h"]:
        out.append("wire groove shows above the hat's dark band, %g mm" % spec["band_h"])
    shortest = min(r["len"] for r in rows(spec) if r["stepped"])
    if spec["run_cross"] >= shortest:
        out.append("wire groove's crossing at the tip is longer than the shortest strip arm, %.1f mm"
                   % shortest)
    if spec["step_w"] >= spec["frame_d"] - MIN_WALL:
        out.append("strip step leaves under %g mm of lip on the closed side" % MIN_WALL)
    if spec["frame_d"] - spec["notch_w"] < MIN_NOTCH_WALL or spec["notch_w"] > spec["step_w"]:
        out.append("wire notch leaves under %g mm of mast wall" % MIN_NOTCH_WALL)
    island = spec["hat_d"] - 2 * spec["skin"] - 2 * spec["groove_c"]
    if (island - spec["frame_d"] - 2 * spec["slot_c"]) / 2 < MIN_SLOT_WALL:
        out.append("tenon slot leaves under %g mm of boom beside the groove" % MIN_SLOT_WALL)
    if spec["groove_d"] > spec["boom_h"] - MIN_WALL or spec["skirt"] > spec["groove_d"]:
        out.append("groove and skirt do not suit a boom %g mm tall" % spec["boom_h"])
    if spec["mast_bolt"]:
        hole = spec["pilot_d"] / 2
        if (spec["bolt_u"] - hole - spec["chan_w"] / 2 < MIN_PILOT_EDGE
                or spec["tenon_w"] / 2 - spec["bolt_u"] - hole < MIN_PILOT_EDGE
                or spec["pilot_l"] >= spec["tenon_l"]):
            out.append("mast bolt's pilot hole is too close to the channel or the tenon's edge")
    if spec["tier_pitch"] - spec["band_h"] < MIN_LIT:
        out.append("under %g mm of lit band between dark bands" % MIN_LIT)
    return out
