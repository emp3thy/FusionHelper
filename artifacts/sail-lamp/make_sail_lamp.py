"""Generate a Fusion authoring script for one part of the sail lamp.

    python artifacts/sail-lamp/make_sail_lamp.py <frame|hat|boom>
        [--t1] [--set key=value ...] [--name NAME] [--out-dir DIR] [--layers-only]

Reads spec.json, applies the T1 test-piece overrides (--t1) and any --set
overrides, refuses a spec that sail_geom.check() faults, and writes
<NAME>_author.py: generated tables in front of parts/common_part.py and
parts/<part>_part.py, which hold the hand-written build logic. NAME defaults
to the part, or t1_<part> with --t1. For the hat it also writes
out/<NAME>_layers.json, the heights at which the slicer changes filament.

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
import sail_geom as g  # noqa: E402

PARTS = ("frame", "hat", "boom")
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
    # the channel runs from the tenon's foot to LAP above the top edge of the first stepped crossbar
    chan_top = "( %s - %s - %s )" % (down(max(first, 2)), tall, LAP)
    cut_spine = [("0 mm", "chan_w / 2",
                  "0 mm - ( frame_l + %s ) / 2" % chan_top, "( frame_l - %s ) / 2" % chan_top)]
    pilot = None
    e = g.expect(spec)
    expect = {"frame_body_mm3": round(e["frame_body_mm3"], 3),
              "frame_cut_mm3": round(e["frame_cut_mm3"], 3),
              "frame_notch_mm3": round(e["frame_notch_mm3"], 3),
              "bbox_mm": g.frame_bbox(spec)}
    if spec["mast_bolt"]:
        pilot = {"u": "bolt_u", "z": "frame_d / 2", "dia": "pilot_d", "depth": "pilot_l"}
        expect["pilot_mm3"] = round(math.pi * (spec["pilot_d"] / 2) ** 2 * spec["pilot_l"], 3)
    tables = [("SPINE_RECTS", tuple(spine)), ("ARMS_A_RECTS", tuple(arms_a)),
              ("ARMS_B_RECTS", tuple(arms_b)), ("CUT_SPINE_RECTS", tuple(cut_spine)),
              ("CUT_A_RECTS", tuple(cut_a)), ("CUT_B_RECTS", tuple(cut_b)),
              ("NOTCH_A_RECTS", tuple(notch_a)), ("NOTCH_B_RECTS", tuple(notch_b)),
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


TABLES = {"frame": frame_tables, "hat": hat_tables, "boom": boom_tables}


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
           'sail_geom.py; the build logic after them is parts/common_part.py and\n'
           'parts/%s_part.py, pasted in.\n"""\n' % (part, name, part, part),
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
    ("t1_hat_08_band8", ["hat", "--t1", "--set", "band_h=8"]),
    ("boom", ["boom"]),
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
    problems = g.check(spec)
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
