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

PARTS = ("frame",)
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
        ("arm_h", mm(spec["arm_h"]), "mm", "arm height, side A"),
        ("arm_h_b", mm(spec["arm_h_b"]), "mm", "arm height, side B"),
        ("step_d", mm(spec["step_d"]), "mm", "strip step depth into the arm's top, side A"),
        ("step_d_b", mm(spec["step_d_b"]), "mm", "strip step depth, side B"),
        ("tier_pitch", mm(spec["tier_pitch"]), "mm", "arm to arm"),
    ]
    if full:
        params.append(("tip_l", mm(spec["tip_l"]), "mm", "mast above the top arm"))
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
    head = "tip_l + arm_h" if full else tall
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
    arms_a, arms_b, cut_a, cut_b = [], [], [], []
    for r in rows:
        ln, d = "len_%02d" % r["i"], down(r["i"])
        cx = "( mast_w / 2 + %s + %s ) / 2" % (ln, LAP)
        hx = "( mast_w / 2 + %s - %s ) / 2" % (ln, LAP)
        arms_a.append(("0 mm - " + cx, hx, "0 mm - ( %s - arm_h / 2 )" % d, "arm_h / 2"))
        arms_b.append((cx, hx, "0 mm - ( %s - arm_h_b / 2 )" % d, "arm_h_b / 2"))
        if r["stepped"]:
            cut_a.append(("0 mm - " + cx, hx,
                          "0 mm - ( %s - arm_h + step_d / 2 )" % d, "step_d / 2"))
            cut_b.append((cx, hx,
                          "0 mm - ( %s - arm_h_b + step_d_b / 2 )" % d, "step_d_b / 2"))
    # the channel runs from the tenon's foot to LAP above the top edge of the first stepped crossbar
    chan_top = "( %s - %s - %s )" % (down(max(first, 2)), tall, LAP)
    cut_spine = [("0 mm", "chan_w / 2",
                  "0 mm - ( frame_l + %s ) / 2" % chan_top, "( frame_l - %s ) / 2" % chan_top)]
    pilot = None
    e = g.expect(spec)
    expect = {"frame_body_mm3": round(e["frame_body_mm3"], 3),
              "frame_cut_mm3": round(e["frame_cut_mm3"], 3),
              "bbox_mm": g.frame_bbox(spec)}
    if spec["mast_bolt"]:
        pilot = {"u": "bolt_u", "z": "frame_d / 2", "dia": "pilot_d", "depth": "pilot_l"}
        expect["pilot_mm3"] = round(math.pi * (spec["pilot_d"] / 2) ** 2 * spec["pilot_l"], 3)
    tables = [("SPINE_RECTS", tuple(spine)), ("ARMS_A_RECTS", tuple(arms_a)),
              ("ARMS_B_RECTS", tuple(arms_b)), ("CUT_SPINE_RECTS", tuple(cut_spine)),
              ("CUT_A_RECTS", tuple(cut_a)), ("CUT_B_RECTS", tuple(cut_b)), ("PILOT", pilot)]
    opts = {"max_bodies": 4, "liveness_budget_s": 300}
    return params, tables, expect, opts


TABLES = {"frame": frame_tables}


# ---- rendering -----------------------------------------------------------

def _literal(name, value):
    if isinstance(value, (tuple, list)) and value and isinstance(value[0], (tuple, list)):
        body = "".join("    %r,\n" % (tuple(v),) for v in value)
        return "%s = (\n%s)\n" % (name, body)
    if isinstance(value, dict):
        body = "".join("    %r: %r,\n" % kv for kv in value.items())
        return "%s = {\n%s}\n" % (name, body)
    return "%s = %r\n" % (name, value)


def render(part, spec, name):
    """The text of <name>_author.py: tables first, then the build logic."""
    params, tables, expect, opts = TABLES[part](spec)
    out = ['"""Sail lamp %s (%s). GENERATED by make_sail_lamp.py from spec.json: do not\n'
           'edit. Change spec.json or parts/%s_part.py and regenerate.\n\n'
           'Build it in a new, empty Fusion document. The tables below come from\n'
           'sail_geom.py; the build logic after them is parts/common_part.py and\n'
           'parts/%s_part.py, pasted in.\n"""\n' % (part, name, part, part),
           "FH_ATTEMPT = 1\n",
           "FH_OPTS = %r\n" % (opts,),
           "INTERFERENCE_ALLOWED = []\n",
           "CLEARANCES = []\n",
           "EXPECT_DEAD = []\n",
           "NAME = %r\n" % name,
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


def _value(text):
    try:
        return json.loads(text)
    except ValueError:
        return text


def main(argv=None):
    ap = argparse.ArgumentParser(description="Generate a sail lamp authoring script.")
    ap.add_argument("part", choices=PARTS)
    ap.add_argument("--t1", action="store_true", help="the two-tier test piece")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--name")
    ap.add_argument("--out-dir", default=str(HERE))
    ap.add_argument("--layers-only", action="store_true")
    a = ap.parse_args(argv)
    overrides = g.t1_overrides() if a.t1 else {}
    for item in a.set:
        key, _, val = item.partition("=")
        overrides[key] = _value(val)
    spec = g.load_spec(overrides=overrides)
    problems = g.check(spec)
    if problems:
        for p in problems:
            print("cannot build: " + p)
        return 1
    name = a.name or (("t1_" if a.t1 else "") + a.part)
    out_dir = Path(a.out_dir)
    if not a.layers_only:
        path = out_dir / ("%s_author.py" % name)
        path.write_text(render(a.part, spec, name), encoding="utf-8", newline="\n")
        print("wrote", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
