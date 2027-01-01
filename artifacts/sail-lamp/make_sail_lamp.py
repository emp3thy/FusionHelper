"""Generate a Fusion authoring script for one part of the sail lamp, or for
the whole lamp put together from its built parts.

    python artifacts/sail-lamp/make_sail_lamp.py <frame|hat|boom|hull|deck|lamp>
        [--t1] [--set key=value ...] [--name NAME] [--out-dir DIR] [--layers-only]

Reads spec.json, applies the T1 test-piece overrides (--t1) and any --set
overrides, refuses a spec that sail_geom.check() faults (hull_geom.check()
for the hull and the deck, both for the lamp), and writes
<NAME>_author.py: generated tables in front of parts/common_part.py and
parts/<part>_part.py, which hold the hand-written build logic. NAME defaults
to the part, or t1_<part> with --t1. For the hat it also writes
out/<NAME>_layers.json, the heights at which the slicer changes filament.
The lamp's script expects the volumes in out/<part>.log, each part's own build.

Then bundle and gate the result, as three separate commands:

    python -m fusionhelper.bundle artifacts/sail-lamp/<NAME>_author.py
    python -m fusionhelper.preflight artifacts/sail-lamp/<NAME>_author.bundled.py
    python artifacts/sail-lamp/tools/session.py run artifacts/sail-lamp/<NAME>_author.bundled.py
"""
import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hull_geom  # noqa: E402
import lamp_geom  # noqa: E402
import sail_geom as g  # noqa: E402

PARTS = ("frame", "hat", "boom", "hull", "deck", "lamp")
# the module that works a part out, and whose check() can refuse it
GEOMETRY = {"frame": g, "hat": g, "boom": g, "hull": hull_geom, "deck": hull_geom, "lamp": lamp_geom}
LAP = "1 mm"          # how far rectangles overlap, so no two edges coincide


def mm(v):
    return "%g mm" % v


# ---- frame ---------------------------------------------------------------

def frame_tables(spec):
    first, last = spec["first_row"], spec["tiers"] + 1
    full = first == 1
    b_taller = spec["arm_h_b"] > spec["arm_h"]
    tall = "arm_h_b" if b_taller else "arm_h"
    params = [
        ("frame_d", mm(spec["frame_d"]), "mm", "depth of mast and arms; the print's height"),
        ("mast_w", mm(spec["mast_w"]), "mm", "mast width"),
        ("chan_w", mm(spec["chan_w"]), "mm", "wire channel width"),
        ("step_w", mm(spec["step_w"]), "mm", "depth of channel and strip steps from the open side"),
        ("notch_w", mm(spec["notch_w"]), "mm", "depth of the wire notches through the mast wall"),
        ("arm_h", mm(spec["arm_h"]), "mm", "arm height, side A"),
        ("arm_h_b", mm(spec["arm_h_b"]), "mm", "arm height, side B"),
        ("step_d", mm(spec["step_d"]), "mm", "strip step depth into the arm's top, side A"),
        ("step_d_b", mm(spec["step_d_b"]), "mm", "strip step depth, side B"),
        ("run_h", mm(spec["run_h"]), "mm", "wire groove's height up the arm"),
        ("run_d", mm(spec["run_d"]), "mm", "wire groove's depth from the open side"),
        ("run_up", mm(spec["run_up"]), "mm", "arm left under the wire groove"),
        ("run_cross", mm(spec["run_cross"]), "mm",
         "how much of the arm's tip is open between groove and strip seat"),
        ("tier_pitch", mm(spec["tier_pitch"]), "mm", "arm to arm"),
    ]
    if full:
        params.append(("tip_l", mm(spec["tip_l"]), "mm", "hat's outer top above the top arm"))
        params.append(("top_gap", mm(spec["top_gap"]), "mm",
                       "mast top below the hat's outer top, clear of the cap"))
    params += [
        ("tenon_l", mm(spec["tenon_l"]), "mm", "tenon length below the sail's foot"),
        ("tenon_w", mm(spec["tenon_w"]), "mm", "tenon width"),
    ]
    if spec["mast_bolt"]:
        params += [
            ("bolt_u", mm(spec["bolt_u"]), "mm", "mast bolt, forward of the mast centreline"),
            ("pilot_d", mm(spec["pilot_d"]), "mm", "pilot hole for an M3 bolt cutting its own thread"),
            ("pilot_l", mm(spec["pilot_l"]), "mm", "pilot hole depth"),
        ]
    rows = g.rows(spec)
    for r in rows:
        params.append(("len_%02d" % r["i"], "%.4f mm" % r["len"], "mm",
                       "arm %d length from the mast's side; generated from the outline" % r["i"]))
    head = "tip_l - top_gap + arm_h" if full else tall
    params += [
        ("head_l", head, "mm", "mast top down to the first crossbar's bottom edge"),
        ("frame_l", "head_l + %d * tier_pitch + tenon_l" % (last - first), "mm",
         "mast top down to the tenon's foot"),
    ]

    def down(i):                 # the bottom edge of crossbar i, below the mast top
        k = i - first
        return "head_l" if k == 0 else "head_l + %d * tier_pitch" % k

    spine = [
        ("0 mm", "mast_w / 2",
         "0 mm - ( frame_l - tenon_l + %s ) / 2" % LAP, "( frame_l - tenon_l + %s ) / 2" % LAP),
        ("0 mm", "tenon_w / 2",
         "0 mm - ( frame_l - ( tenon_l + %s ) / 2 )" % LAP, "( tenon_l + %s ) / 2" % LAP),
    ]
    arms_a, arms_b, cut_a, cut_b, notch_a, notch_b = [], [], [], [], [], []
    run_a, run_b, cross_a, cross_b = [], [], [], []
    # a strip step runs from the arm's tip to the mast's side; a notch crosses the mast wall
    scx, shx = "mast_w / 2 + %s / 2", "%s / 2"
    # a notch runs from LAP inside the channel to the mast's side and no further:
    # it is as tall as the arm, and past the mast's side it would bite into the
    # arm below the strip step
    ncx = "( mast_w / 2 + chan_w / 2 - %s ) / 2" % LAP
    nhx = "( mast_w / 2 - chan_w / 2 + %s ) / 2" % LAP
    for r in rows:
        ln, d = "len_%02d" % r["i"], down(r["i"])
        cx = "( mast_w / 2 + %s + %s ) / 2" % (ln, LAP)
        hx = "( mast_w / 2 + %s - %s ) / 2" % (ln, LAP)
        arms_a.append(("0 mm - " + cx, hx, "0 mm - ( %s - arm_h / 2 )" % d, "arm_h / 2"))
        arms_b.append((cx, hx, "0 mm - ( %s - arm_h_b / 2 )" % d, "arm_h_b / 2"))
        if r["stepped"]:
            ya = ("0 mm - ( %s - arm_h + step_d / 2 )" % d, "step_d / 2")
            yb = ("0 mm - ( %s - arm_h_b + step_d_b / 2 )" % d, "step_d_b / 2")
            cut_a.append(("0 mm - ( %s )" % (scx % ln), shx % ln) + ya)
            cut_b.append((scx % ln, shx % ln) + yb)
            # a notch is as tall as its arm
            notch_a.append(("0 mm - " + ncx, nhx, "0 mm - ( %s - arm_h / 2 )" % d, "arm_h / 2"))
            notch_b.append((ncx, nhx, "0 mm - ( %s - arm_h_b / 2 )" % d, "arm_h_b / 2"))
            # the wire groove lies along the whole strip step, lower down the arm
            yr = ("0 mm - ( %s - run_up - run_h / 2 )" % d, "run_h / 2")
            run_a.append(("0 mm - ( %s )" % (scx % ln), shx % ln) + yr)
            run_b.append((scx % ln, shx % ln) + yr)
            # the crossing at the tip is drawn from the groove's lower edge to
            # the arm's top: groove and step are already cut, so only the wall
            # between them goes, and no size is a difference that could reach zero
            xcx, xhx = "mast_w / 2 + %s - run_cross / 2" % ln, "run_cross / 2"
            cross_a.append(("0 mm - ( %s )" % xcx, xhx,
                            "0 mm - ( %s - ( arm_h + run_up ) / 2 )" % d, "( arm_h - run_up ) / 2"))
            cross_b.append((xcx, xhx,
                            "0 mm - ( %s - ( arm_h_b + run_up ) / 2 )" % d, "( arm_h_b - run_up ) / 2"))
    # the channel runs from the tenon's foot to LAP above the top edge of the first stepped crossbar
    chan_top = "( %s - %s - %s )" % (down(max(first, 2)), tall, LAP)
    cut_spine = [("0 mm", "chan_w / 2",
                  "0 mm - ( frame_l + %s ) / 2" % chan_top, "( frame_l - %s ) / 2" % chan_top)]
    pilot = None
    e = g.expect(spec)
    expect = {"frame_body_mm3": round(e["frame_body_mm3"], 3),
              "frame_cut_mm3": round(e["frame_cut_mm3"], 3),
              "frame_notch_mm3": round(e["frame_notch_mm3"], 3),
              "frame_run_mm3": round(e["frame_run_mm3"], 3),
              "bbox_mm": g.frame_bbox(spec)}
    if spec["mast_bolt"]:
        pilot = {"u": "bolt_u", "z": "frame_d / 2", "dia": "pilot_d", "depth": "pilot_l"}
        expect["pilot_mm3"] = round(math.pi * (spec["pilot_d"] / 2) ** 2 * spec["pilot_l"], 3)
    tables = [("SPINE_RECTS", tuple(spine)), ("ARMS_A_RECTS", tuple(arms_a)),
              ("ARMS_B_RECTS", tuple(arms_b)), ("CUT_SPINE_RECTS", tuple(cut_spine)),
              ("CUT_A_RECTS", tuple(cut_a)), ("CUT_B_RECTS", tuple(cut_b)),
              ("NOTCH_A_RECTS", tuple(notch_a)), ("NOTCH_B_RECTS", tuple(notch_b)),
              ("RUN_A_RECTS", tuple(run_a)), ("RUN_B_RECTS", tuple(run_b)),
              ("CROSS_A_RECTS", tuple(cross_a)), ("CROSS_B_RECTS", tuple(cross_b)),
              ("PILOT", pilot)]
    opts = {"max_bodies": 4, "liveness_budget_s": 300}
    return params, tables, expect, opts


# ---- hat -----------------------------------------------------------------

def hat_tables(spec):
    sliced = spec.get("slice_v") is not None
    params = [
        ("hat_d", mm(spec["hat_d"]), "mm", "face to face"),
        ("edge_r", mm(spec["edge_r"]), "mm", "round on the edge of each face"),
        ("skin", mm(spec["skin"]), "mm", "shell thickness, measured inward"),
    ]
    if sliced:
        params.append(("slice_z", mm(spec["skirt"] + spec["slice_v"]), "mm",
                       "top of the test slice above the bed"))
    e = g.expect(spec)
    w, d, h = g.hat_bbox(spec)
    full_top = spec["skirt"] + g.sail_h(spec)
    expect = {"hat_solid_mm3": round(e["hat_solid_mm3"], 3),
              "hat_shell_mm3": round(e["hat_shell_mm3"], 3),
              "bbox_mm": (w, d, h),
              "no_overhang_below_mm": h if sliced else full_top - spec["head_h"]}
    outline = tuple((round(u, 4), round(z, 4)) for u, z in g.outline_pts(spec))
    # the shell is cut at every colour change, so each band is a body of its own
    bands = tuple(g.band_table(spec))
    tables = [("OUTLINE", outline), ("SLICED", sliced), ("BANDS", bands)]
    opts = {"max_bodies": len(bands) + 4, "liveness_budget_s": 120}
    return params, tables, expect, opts


def hat_layers(spec, layer_h):
    """Where the slicer changes filament: heights above the bed. The print
    starts in the dark filament."""
    table = g.band_table(spec, layer_h)
    return {"layer_h": layer_h, "start": table[0][2], "height": table[-1][1],
            "changes": [{"z": z0, "to": kind} for z0, _z1, kind in table[1:]]}


# ---- boom ----------------------------------------------------------------

def boom_tables(spec):
    hat_l, hat_d, _h = g.hat_bbox(spec)
    params = [
        ("boom_l", mm(spec["boom_l"]), "mm", "length along the sail"),
        ("boom_w", mm(spec["boom_w"]), "mm", "width through the sail"),
        ("boom_h", mm(spec["boom_h"]), "mm", "height; the print's height"),
        ("boom_r", mm(spec["boom_r"]), "mm", "round on the four upright corners"),
        ("end_lip", mm((spec["boom_l"] - hat_l) / 2), "mm", "boom past the hat at each end"),
        ("side_lip", mm((spec["boom_w"] - hat_d) / 2), "mm", "boom past the hat on each face"),
        ("edge_r", mm(spec["edge_r"]), "mm", "the hat's edge round, which the groove follows"),
        ("skin", mm(spec["skin"]), "mm", "the hat's skin"),
        ("groove_c", mm(spec["groove_c"]), "mm", "groove clearance each side of the skin"),
        ("groove_d", mm(spec["groove_d"]), "mm", "groove depth"),
        ("tenon_w", mm(spec["tenon_w"]), "mm", "the frame's tenon, along the sail"),
        ("frame_d", mm(spec["frame_d"]), "mm", "the frame's tenon, through the sail"),
        ("slot_c", mm(spec["slot_c"]), "mm", "slot clearance each side of the tenon"),
        ("bolt_off", mm(spec["boom_bolt_off"]), "mm", "boom bolts either side of the mast"),
        ("pilot_d", mm(spec["pilot_d"]), "mm", "pilot hole for a self-tapping M3"),
        ("pilot_l", mm(spec["boom_pilot_l"]), "mm", "pilot depth up from the underside"),
    ]
    e = g.expect(spec)
    expect = dict((k, round(e[k], 3)) for k in (
        "boom_mm3", "boom_ends_mm3", "boom_groove_mm3", "boom_slot_mm3", "boom_pilot_mm3"))
    expect["bbox_mm"] = (spec["boom_l"], spec["boom_w"], spec["boom_h"])
    expect["groove_w_mm"] = round(spec["skin"] + 2 * spec["groove_c"], 4)
    # (centre, half size) along the sail, then through it
    tables = [
        ("POCKET", ("0 mm", "boom_l / 2 - end_lip + groove_c",
                    "0 mm", "boom_w / 2 - side_lip + groove_c")),
        ("ISLAND", ("0 mm", "boom_l / 2 - end_lip - skin - groove_c",
                    "0 mm", "boom_w / 2 - side_lip - skin - groove_c")),
        ("SLOT", ("0 mm", "tenon_w / 2 + slot_c", "0 mm", "frame_d / 2 + slot_c")),
    ]
    # bolt_off moves the two pilot holes apart symmetrically: no volume, area,
    # centroid or box changes, so the liveness sweep cannot see it. The boom
    # script steps it and reads the holes back instead.
    opts = {"max_bodies": 4, "liveness_budget_s": 180, "expect_dead": ("bolt_off",)}
    return params, tables, expect, opts


# ---- hull ----------------------------------------------------------------

def _stations(spec):
    """Where the hull's cavity and the lid are both measured across: the
    supply's aft end, the mast, the supply's forward end."""
    return spec["psu_x"], spec["mast_x"], spec["psu_x"] + spec["psu"][0]


def _posts_table(spec):
    """Each deck post's centre, and the parameters that place it."""
    return tuple((x, y, "post_%s_x" % end, "post_%s_y" % end)
                 for (x, y), end in zip(hull_geom.posts(spec), ("aft", "aft", "fwd", "fwd")))


def _posts_params(spec):
    (aft_x, fwd_x), (aft_y, fwd_y) = spec["post_x"], spec["post_y"]
    return [
        ("post_aft_x", mm(aft_x), "mm", "aft pair of posts, forward of the stern"),
        ("post_fwd_x", mm(fwd_x), "mm", "forward pair of posts, forward of the stern"),
        ("post_aft_y", mm(aft_y), "mm", "aft pair of posts, either side of the centreline"),
        ("post_fwd_y", mm(fwd_y), "mm", "forward pair of posts, either side of the centreline"),
    ]


def hull_tables(spec):
    bosses = hull_geom.ctrl_bosses(spec)
    params = [
        ("hull_h", mm(spec["hull_h"]), "mm", "the side's lowest point above the bed"),
        ("side_lean", "%g deg" % spec["side_lean"], "deg", "lean of the sides, inward towards the bottom"),
        ("bilge_c", mm(spec["bilge_c"]), "mm", "height of the 45 degree chamfer along the bottom of the sides"),
        ("hull_wall", mm(spec["hull_wall"]), "mm", "wall and floor"),
        ("wl", mm(spec["wl"]), "mm", "waterline: where the hull is cut into its two bodies"),
        ("lid_t", mm(spec["lid_t"]), "mm", "deck lid; its underside rests on the posts"),
        ("post_d", mm(spec["post_d"]), "mm", "deck posts"),
        *_posts_params(spec),
        ("deck_bore_d", mm(spec["deck_bore_d"]), "mm", "bore for the bolt's head, up from the bed"),
        ("deck_bore_h", mm(spec["deck_bore_h"]), "mm", "height of that bore"),
        ("deck_clear_d", mm(spec["deck_clear_d"]), "mm", "clearance hole for an M3 bolt, on through the post"),
        ("fit_z", mm(spec["fit_z"]), "mm", "centres of the two transom holes above the bed, on the outer face"),
        ("cord_hole_d", mm(spec["cord_hole_d"]), "mm", "hole for the mains lead's cable gland"),
        ("cord_y", mm(spec["cord_y"]), "mm", "that hole's centre; starboard is minus"),
        ("dial_hole_d", mm(spec["dial_hole_d"]), "mm", "hole for the potentiometer's bush"),
        ("dial_y", mm(spec["dial_y"]), "mm", "that hole's centre; port is plus"),
        ("ctrl_z", mm(spec["ctrl_z"]), "mm", "top of the controller board's pillars, the board's underside"),
        ("ctrl_aft_x", mm(bosses[0][0]), "mm", "aft pair of pillars, forward of the stern"),
        ("ctrl_fwd_x", mm(bosses[-1][0]), "mm", "forward pair of pillars, forward of the stern"),
        ("ctrl_y", mm(bosses[0][1]), "mm", "pillars either side of the centreline"),
        ("ctrl_boss_d", mm(spec["ctrl_boss_d"]), "mm", "pillars"),
        ("ctrl_pilot_d", mm(spec["ctrl_pilot_d"]), "mm", "pilot hole an M3 bolt taps for itself"),
        ("ctrl_pilot_l", mm(spec["ctrl_pilot_l"]), "mm", "pilot depth down from the pillar's top"),
    ]
    half = [(round(x, 4) + 0.0, round(y, 4)) for x, y in hull_geom.outline_at(spec, 0.0, n=61)]
    bottom = half + [(x, -y) for x, y in reversed(half[:-1])]
    cavity_x = _stations(spec)
    lid_z = spec["hull_h"] - spec["lid_t"]
    cavity = hull_geom.outline_at(spec, lid_z, inset=spec["hull_wall"], n=1000)
    r_bore, r_clear, n = spec["deck_bore_d"] / 2, spec["deck_clear_d"] / 2, len(hull_geom.posts(spec))
    cone = r_bore - r_clear                                # 45 degrees, so as tall as it is wide
    bore = (r_bore ** 2 * spec["deck_bore_h"]
            + cone * (r_bore ** 2 + r_bore * r_clear + r_clear ** 2) / 3
            + r_clear ** 2 * (lid_z - spec["deck_bore_h"] - cone))
    holes = hull_geom.transom_holes(spec)
    e = hull_geom.expect(spec)
    expect = {"hull_outer_mm3": round(e["hull_outer_mm3"], 3),
              "posts_mm3": round(n * math.pi * (spec["post_d"] / 2) ** 2 * (lid_z - spec["hull_wall"]), 3),
              "bores_mm3": round(n * math.pi * bore, 3),
              "ctrl_bosses_mm3": round(hull_geom.boss_volume(spec), 3),
              "ctrl_pilots_mm3": round(len(bosses) * math.pi * (spec["ctrl_pilot_d"] / 2) ** 2
                                       * spec["ctrl_pilot_l"], 3),
              # round holes, square through the wall
              "transom_holes_mm3": round(spec["hull_wall"] * sum(
                  math.pi * (d / 2) ** 2 for _y, _z, d in holes.values()), 3),
              "bbox_mm": tuple(round(v, 4) for v in e["hull_bbox_mm"]),
              "cavity_42_mm": tuple(round(hull_geom.y_on(cavity, x), 4) for x in cavity_x),
              "end_wall_mm": (spec["hull_wall"], spec["hull_wall"])}
    tables = [
        ("BOTTOM", tuple(bottom)),
        ("PROFILE", tuple((round(x, 4), round(z, 4)) for x, z in hull_geom.profile(spec))),
        ("POSTS", _posts_table(spec)),
        # name, centre (y, z), and the parameters for its y and its diameter
        ("HOLES", tuple((k, y, z, k + "_y", k + "_hole_d") for k, (y, z, _d) in holes.items())),
        # a hole's centre above the transom's foot, measured up the face
        ("HOLE_UP", "( fit_z - %s ) / cos( %.6f deg )"
         % (mm(hull_geom.transom(spec)[0][1]), hull_geom.transom_lean(spec))),
        ("BOSSES", tuple((x, y, "ctrl_%s_x" % end, "ctrl_y")
                         for (x, y), end in zip(bosses, ("aft", "aft", "fwd", "fwd")))),
        ("CAVITY_X", cavity_x),
        # past the top, and past both sides: the profile cuts it
        ("TALL", "hull_h + 1 mm"),
        ("ACROSS", mm(3 * spec["hull_b"])),
    ]
    # these move a pair of posts, or the pillars, apart symmetrically, which
    # the liveness sweep cannot see; the hull script steps each and reads the
    # bores back, as the boom's does for bolt_off.
    opts = {"max_bodies": 6, "liveness_budget_s": 300,
            "expect_dead": ("post_aft_y", "post_fwd_y", "ctrl_y")}
    return params, tables, expect, opts


# ---- deck ----------------------------------------------------------------

def deck_tables(spec):
    wire_u, wire_v = spec["wire_hole"]
    params = [
        ("lid_t", mm(spec["lid_t"]), "mm", "the lid's thickness"),
        ("side_lean", "%g deg" % spec["side_lean"], "deg", "lean of the lid's edge, the same as the hull's sides"),
        ("mast_x", mm(spec["mast_x"]), "mm", "the mast, forward of the stern"),
        ("yaw", "%g deg" % spec["yaw"], "deg", "the sail's forward end, to starboard of the bow"),
        ("plinth_l", mm(spec["plinth_l"]), "mm", "plinth length along the sail"),
        ("plinth_aft", mm(spec["plinth_aft"]), "mm", "how much of that lies aft of the mast"),
        ("plinth_w", mm(spec["plinth_w"]), "mm", "plinth width"),
        ("plinth_h", mm(spec["plinth_h"]), "mm", "plinth height above the lid"),
        ("tenon_w", mm(spec["tenon_w"]), "mm", "the frame's tenon, along the sail"),
        ("frame_d", mm(spec["frame_d"]), "mm", "the frame's tenon, through the sail"),
        ("slot_c", mm(spec["slot_c"]), "mm", "slot clearance each side of the tenon"),
        ("bolt_u", mm(spec["bolt_u"]), "mm", "mast bolt, forward of the mast's centreline"),
        ("boom_bolt_off", mm(spec["boom_bolt_off"]), "mm", "boom bolts either side of the mast"),
        ("deck_clear_d", mm(spec["deck_clear_d"]), "mm", "clearance hole for an M3 bolt"),
        ("wire_u", mm(wire_u), "mm", "wire hole along the sail"),
        ("wire_v", mm(wire_v), "mm", "wire hole through the sail"),
        ("wire_off", mm(spec["wire_off"]), "mm", "wire hole's centre, towards the frame's open side"),
        *_posts_params(spec),
        ("deck_pilot_d", mm(spec["deck_pilot_d"]), "mm", "pilot hole an M3 bolt taps for itself"),
        ("deck_pilot_l", mm(spec["deck_pilot_l"]), "mm", "pilot depth up from the lid's underside"),
    ]

    def r4(points):
        return tuple((round(x, 4), round(y, 4)) for x, y in points)

    def corners(u0, u1, v0, v1):
        return r4(hull_geom.to_hull(spec, u, v) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)))

    half = r4(hull_geom.lid_sketch_outline(spec))
    lid_z = (0.5, spec["lid_t"] - 0.5)          # where the built lid's edge is measured, up from its underside
    aft, fwd_low, fwd_top = hull_geom.lid_ends(spec)
    holes = hull_geom.lid_holes(spec)
    x_at, lid_t, tall = _stations(spec), spec["lid_t"], spec["lid_t"] + spec["plinth_h"]
    slot_u, slot_v = spec["tenon_w"] / 2 + spec["slot_c"], spec["frame_d"] / 2 + spec["slot_c"]
    off = spec["wire_off"]
    clear, pilot = (math.pi * (spec[k] / 2) ** 2 for k in ("deck_clear_d", "deck_pilot_d"))
    e = hull_geom.expect(spec)
    expect = {"lid_mm3": round(e["lid_mm3"], 3),
              "plinth_mm3": round(e["plinth_mm3"], 3),
              "slot_mm3": round(4 * slot_u * slot_v * spec["plinth_h"], 3),
              "mast_bolt_mm3": round(clear * lid_t, 3),
              "wire_mm3": round(wire_u * wire_v * lid_t, 3),
              "boom_bolts_mm3": round(len(holes["boom_bolts"]) * clear * tall, 3),
              "deck_pilots_mm3": round(len(holes["deck_pilots"]) * pilot * spec["deck_pilot_l"], 3),
              "bbox_mm": tuple(round(v, 4) for v in e["deck_bbox_mm"]),
              "lid_half_mm": tuple(tuple(round(hull_geom.y_on(hull_geom.lid_outline(spec, up), x), 4) for x in x_at)
                                   for up in lid_z),
              "lid_ends_mm": tuple((round(aft, 4), round(fwd_low + (fwd_top - fwd_low) * up / lid_t, 4))
                                   for up in lid_z),
              "slot_corners_mm": corners(-slot_u, slot_u, -slot_v, slot_v),
              "wire_corners_mm": corners(-wire_u / 2, wire_u / 2, -wire_v / 2 - off, wire_v / 2 - off)}
    tables = [
        ("LID", half + tuple((x, -y) for x, y in reversed(half))),
        ("PLINTH", r4(hull_geom.plinth_corners(spec))),
        ("HOLES", {"mast_bolt": r4([holes["mast_bolt"]])[0], "wire": r4([holes["wire"]])[0],
                   "boom_bolts": r4(holes["boom_bolts"]), "deck_pilots": r4(holes["deck_pilots"])}),
        ("POSTS", _posts_table(spec)),
        ("LID_X", x_at),
        ("LID_Z", lid_z),
        ("LID_SIDE", tuple((round(x, 4), round(z, 4)) for x, z in hull_geom.lid_side_view(spec))),
        ("ACROSS", mm(3 * spec["hull_b"])),
        # how far each side lies from the mast: aft, forward, to starboard, to port
        ("PLINTH_SIDES", ("plinth_aft", "plinth_l - plinth_aft", "plinth_w / 2", "plinth_w / 2")),
        ("SLOT_SIDES", ("tenon_w / 2 + slot_c", "tenon_w / 2 + slot_c",
                        "frame_d / 2 + slot_c", "frame_d / 2 + slot_c")),
        ("WIRE_SIDES", ("wire_u / 2", "wire_u / 2", "wire_v / 2 + wire_off", "wire_v / 2 - wire_off")),
    ]
    # these move holes apart symmetrically, which the liveness sweep cannot
    # see; the deck script steps them and reads the holes back
    opts = {"max_bodies": 4, "liveness_budget_s": 300, "expect_dead": ("boom_bolt_off", "post_aft_y", "post_fwd_y")}
    return params, tables, expect, opts


# ---- the whole lamp --------------------------------------------------------

def built_volumes(folder=HERE / "out"):
    """What each part's own build measured, read from its log: mm3 by part,
    and by body for the hull's two pieces."""
    parts, pieces = {}, {}
    for part in lamp_geom.PARTS:
        path = Path(folder) / ("%s.log" % part)
        lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.startswith("FH_RESULT ")]
        if not lines:
            raise ValueError("%s has no FH_RESULT line: build the %s first" % (path.name, part))
        said = json.loads(lines[-1][len("FH_RESULT "):])
        parts[part] = said["volume_mm3"]
        pieces.update(said.get("pieces_mm3", {}))
    return parts, pieces


def lamp_tables(spec):
    deck, seat = spec["hull_h"], spec["hull_h"] + spec["plinth_h"]
    groove = seat + spec["boom_h"] - spec["groove_d"]
    hat = seat + spec["boom_h"] - spec["skirt"]
    top = hat + g.hat_bbox(spec)[2]
    # the lid under the tenon, clear of the wire hole and the mast
    # bolt, and the middle of the hat's skirt at the sail's forward end
    tenon = hull_geom.to_hull(spec, -0.4 * spec["tenon_w"], 0.0)
    skirt = hull_geom.to_hull(spec, g.hat_bbox(spec)[0] / 2 - spec["skin"] / 2, 0.0)
    parts, pieces = built_volumes()
    expect = {"volume_mm3": parts, "pieces_mm3": pieces,
              "bbox_mm": tuple(round(v, 4) for v in lamp_geom.bbox(spec))}
    tables = [
        # each part's turn and shift: three rows of (r, r, r, mm)
        ("PLACES", dict((part, lamp_geom.place(part, spec)) for part in lamp_geom.PARTS)),
        # part, body, its lowest point as it prints, colour
        ("BODIES", tuple(lamp_geom.bodies(spec))),
        # one component for each part, and exactly the bodies it holds
        ("COMPONENTS", lamp_geom.components(spec)),
        # two bodies that pass close without meeting, and the least distance between them
        # bodies that pass close without meeting: at least this far apart, and at most
        # then every joint: the one face each part stands on, where the two touch, and the tenon in its slot
        ("APART", (("boom", "hull_topsides", lamp_geom.MIN_BOOM_HULL, None),
                   ("deck", "hull_topsides") + lamp_geom.DECK_HULL) + lamp_geom.joints(spec)),
        # what, part, which end of it, height
        ("HEIGHTS", (("frame_foot", "frame", "low", deck + lamp_geom.tenon_gap(spec)), ("frame_top", "frame", "high", top - spec["top_gap"]),
                     ("boom_underside", "boom", "low", seat), ("plinth_top", "deck", "high", seat),
                     ("hat_foot", "hat", "low", hat), ("hat_top", "hat", "high", top))),
        # what, body, x, y, the open height to look down from, height
        ("SEATS", (("lid_under_tenon", "deck") + tenon + (seat - 1, deck),
                   ("groove_floor", "boom") + skirt + (seat + spec["boom_h"] - 1, groove))),
        # body below, body above, x, y, height where they meet
        ("BOLTS", tuple(lamp_geom.bolts(spec))),
    ]
    # it has no parameters, so there is nothing for the liveness sweep to step
    return [], tables, expect, {"max_bodies": 40, "liveness": False}


TABLES = {"frame": frame_tables, "hat": hat_tables, "boom": boom_tables, "hull": hull_tables,
          "deck": deck_tables, "lamp": lamp_tables}


# ---- rendering -----------------------------------------------------------

def _py(v):
    """A Python literal, strings in double quotes."""
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, (tuple, list)):
        inner = ", ".join(_py(x) for x in v)
        return "(%s%s)" % (inner, "," if len(v) == 1 else "")
    if isinstance(v, dict):
        return "{%s}" % ", ".join("%s: %s" % (_py(k), _py(x)) for k, x in v.items())
    return repr(v)


def _literal(name, value):
    if isinstance(value, (tuple, list)) and value and isinstance(value[0], (tuple, list)):
        return "%s = (\n%s)\n" % (name, "".join("    %s,\n" % _py(v) for v in value))
    if isinstance(value, dict):
        return "%s = {\n%s}\n" % (name, "".join(
            "    %s: %s,\n" % (_py(k), _py(v)) for k, v in value.items()))
    return "%s = %s\n" % (name, _py(value))


def render(part, spec, name):
    """The text of <name>_author.py: tables first, then the build logic."""
    params, tables, expect, opts = TABLES[part](spec)
    expect_dead = tuple(opts.pop("expect_dead", ()))      # not one of the stub's options
    out = ['"""Sail lamp %s (%s). GENERATED by make_sail_lamp.py from spec.json: do not\n'
           'edit. Change spec.json or parts/%s_part.py and regenerate.\n\n'
           'Build it in a new, empty Fusion document. The tables below come from\n'
           '%s.py; the build logic after them is parts/common_part.py and\n'
           'parts/%s_part.py, pasted in.\n"""\n'
           % (part, name, part, GEOMETRY[part].__name__, part),
           "FH_ATTEMPT = 1\n",
           "FH_OPTS = %s\n" % _py(opts),
           "INTERFERENCE_ALLOWED = []\n",
           "CLEARANCES = []\n",
           "EXPECT_DEAD = %s\n" % _py(expect_dead),
           "NAME = %s\n" % _py(name),
           _literal("SPEC", spec),
           "# (name, expression, unit, note)\n",
           _literal("PARAMS", tuple(params))]
    for tname, value in tables:
        out.append(_literal(tname, value))
    out.append(_literal("EXPECT", expect))
    out.append("\n")
    out.append((HERE / "parts" / "common_part.py").read_text(encoding="utf-8"))
    out.append((HERE / "parts" / ("%s_part.py" % part)).read_text(encoding="utf-8"))
    return "".join(out)


# Everything this folder builds: the name, and the arguments that make it.
BUILDS = (
    ("frame", ["frame"]),
    ("t1_frame", ["frame", "--t1"]),
    ("hat", ["hat"]),
    ("t1_hat_06", ["hat", "--t1", "--set", "skin=0.6"]),
    ("t1_hat_08", ["hat", "--t1"]),
    ("t1_hat_10", ["hat", "--t1", "--set", "skin=1.0"]),
    ("t1_hat_08_band9", ["hat", "--t1", "--set", "band_h=9"]),
    ("boom", ["boom"]),
    ("hull", ["hull"]),
    ("deck", ["deck"]),
    ("lamp", ["lamp"]),
)


def _override(spec, item):
    """One --set KEY=VALUE as (key, value), or a message saying why not. The
    key must be one the spec has, and the value of the kind it holds there."""
    key, eq, text = item.partition("=")
    if not eq or key not in spec:
        return None, "--set %s: the spec has no key %r" % (item, key)
    old = spec[key]
    if isinstance(old, bool):
        if text.lower() not in ("true", "false"):
            return None, "--set %s: %s is true or false" % (item, key)
        return (key, text.lower() == "true"), None
    try:
        value = json.loads(text)
    except ValueError:
        value = None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None, "--set %s: %s takes a number" % (item, key)
    return (key, float(value)), None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Generate a sail lamp authoring script.")
    ap.add_argument("part", choices=PARTS + ("all",),
                    help="one part, or 'all' for every script and layer table in BUILDS")
    ap.add_argument("--t1", action="store_true", help="the two-tier test piece")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--name")
    ap.add_argument("--spec", help="a spec file other than spec.json")
    ap.add_argument("--layer-h", type=float, default=0.2,
                    help="the slicer's layer height, for the hat's colour-change table")
    ap.add_argument("--out-dir", default=str(HERE))
    ap.add_argument("--layers-only", action="store_true")
    a = ap.parse_args(argv)
    if a.part == "all":
        worst = 0
        for name, args in BUILDS:
            extra = ["--name", name, "--out-dir", a.out_dir, "--layer-h", repr(a.layer_h)]
            if a.spec:
                extra += ["--spec", a.spec]
            worst = max(worst, main(args + extra))
        return worst
    name = a.name or (("t1_" if a.t1 else "") + a.part)
    base = g.load_spec(a.spec)
    overrides = g.t1_overrides() if a.t1 else {}
    for item in a.set:
        pair, why = _override(base, item)
        if pair is None:
            print("%s: %s" % (name, why))
            return 2
        overrides[pair[0]] = pair[1]
    spec = g.load_spec(a.spec, overrides=overrides)
    problems = GEOMETRY[a.part].check(spec)
    if problems:
        for p in problems:
            print("%s: cannot build: %s" % (name, p))
        return 1
    out_dir = Path(a.out_dir)
    if not a.layers_only:
        path = out_dir / ("%s_author.py" % name)
        path.write_text(render(a.part, spec, name), encoding="utf-8", newline="\n")
        print("wrote", path)
    if a.part == "hat":
        layers = out_dir / "out" / ("%s_layers.json" % name)
        layers.parent.mkdir(parents=True, exist_ok=True)
        layers.write_text(json.dumps(hat_layers(spec, a.layer_h), indent=1) + "\n",
                          encoding="utf-8", newline="\n")
        print("wrote", layers)
    return 0


if __name__ == "__main__":
    sys.exit(main())
