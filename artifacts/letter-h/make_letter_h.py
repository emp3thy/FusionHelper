"""Generate letter_h_author.py from a design spec.

The spec is what the design page saves (https://claude.ai/artifact/
9SGYbq2C9NLGNNjfyQaszq, source in design/): the silhouette, the size, and
every glyph already placed. This script does no layout. It turns the placed
glyphs into polygons, checks them, and writes them as data tables in front
of letter_h_part.py, which holds the build logic.

    python make_letter_h.py [spec.json]     (default: spec.json beside this file)

Then bundle and gate the result as usual:

    python -m fusionhelper.bundle artifacts/letter-h/letter_h_author.py
    python -m fusionhelper.preflight artifacts/letter-h/letter_h_author.bundled.py

Checks made here, before anything reaches Fusion:
  * every lettering vertex lies on its face, clear of the chamfer;
  * no two polygons in one sketch overlap (each sketch must yield exactly
    one profile per polygon, so nested or touching outlines are split
    across sketches by nesting level);
  * no sketch carries more than LINE_CAP lines (hazards.md: sketch cost is
    superlinear; chunk line art).
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LINE_CAP = 280          # sketch lines per sketch
SIMPLIFY_MM = 0.02      # chord error allowed when thinning glyph outlines
EDGE_CLEAR_MM = 0.5     # lettering stays this far inside the chamfer
ROLES = ("text", "accent", "quiet")
PARAM_NOTES = {
    "letter_h": "height of the H when standing",
    "letter_w": "overall width of the H",
    "leg_w": "width of each leg (the serifs of the I)",
    "bar_t": "crossbar thickness (the stem of the I)",
    "depth": "front-to-back thickness; sets how hard it is to tip",
    "corner_r": "round on the edges running through the thickness",
    "edge_ch": "chamfer round the front and back faces",
    "inlay_d": "depth of the colour inlay in the front face",
    "deboss_d": "depth of engraved lettering",
}


# ---- geometry -----------------------------------------------------------

def area(p):
    return sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1]
               for i in range(len(p))) / 2


def inside(pt, poly):
    x, y = pt
    hit = False
    for i in range(len(poly)):
        (x0, y0), (x1, y1) = poly[i - 1], poly[i]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit


def seg_dist(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    t = ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / (ax * ax + ay * ay)
    t = min(1.0, max(0.0, t))
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)


def _dp(pts, tol):
    if len(pts) < 3:
        return pts
    a, b = pts[0], pts[-1]
    worst, at = 0.0, 0
    for i in range(1, len(pts) - 1):
        d = seg_dist(pts[i], a, b)
        if d > worst:
            worst, at = d, i
    if worst <= tol:
        return [a, b]
    return _dp(pts[:at + 1], tol)[:-1] + _dp(pts[at:], tol)


def simplify(poly, tol):
    """Douglas-Peucker on a closed polygon, anchored at its two extreme
    points so the split is stable."""
    lo = min(range(len(poly)), key=lambda i: poly[i])
    hi = max(range(len(poly)), key=lambda i: poly[i])
    if lo > hi:
        lo, hi = hi, lo
    first = _dp(poly[lo:hi + 1], tol)
    second = _dp(poly[hi:] + poly[:lo + 1], tol)
    out = first[:-1] + second[:-1]
    return out if len(out) >= 3 else poly


def circle3(p, q, s):
    (x1, y1), (x2, y2), (x3, y3) = p, q, s
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    ux = ((x1 * x1 + y1 * y1) * (y2 - y3) + (x2 * x2 + y2 * y2) * (y3 - y1)
          + (x3 * x3 + y3 * y3) * (y1 - y2)) / d
    uy = ((x1 * x1 + y1 * y1) * (x3 - x2) + (x2 * x2 + y2 * y2) * (x1 - x3)
          + (x3 * x3 + y3 * y3) * (x2 - x1)) / d
    return ux, uy, math.hypot(x1 - ux, y1 - uy)


def outline_geometry(spec):
    """Walk the outline's lines and three-point arcs. Returns a dense
    polygon, the exact perimeter, and K, the corner term of the chamfer
    volume: a strip of width s inside the outline has area P*s - K*s^2,
    where each sharp corner of signed turn t adds tan(t/2) and the smooth
    remainder of the full turn adds half its angle."""
    cur = tuple(spec["outline"]["start"])
    pts, perim, tangents = [], 0.0, []
    for seg in spec["outline"]["segs"]:
        if seg[0] == "L":
            end = (seg[1], seg[2])
            d = math.hypot(end[0] - cur[0], end[1] - cur[1])
            t = ((end[0] - cur[0]) / d, (end[1] - cur[1]) / d)
            pts.append(cur)
            perim += d
            tangents.append((t, t))
        else:
            mid, end = (seg[1], seg[2]), (seg[3], seg[4])
            cx, cy, r = circle3(cur, mid, end)
            a0 = math.atan2(cur[1] - cy, cur[0] - cx)
            am = (math.atan2(mid[1] - cy, mid[0] - cx) - a0) % (2 * math.pi)
            sweep = (math.atan2(end[1] - cy, end[0] - cx) - a0) % (2 * math.pi)
            if am > sweep:
                sweep -= 2 * math.pi
            n = max(2, int(abs(sweep) / math.radians(0.5)) + 1)
            for k in range(n):
                a = a0 + sweep * k / n
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
            perim += r * abs(sweep)
            sg = 1.0 if sweep > 0 else -1.0
            a1 = a0 + sweep
            tangents.append(((-sg * math.sin(a0), sg * math.cos(a0)),
                             (-sg * math.sin(a1), sg * math.cos(a1))))
        cur = end
    start = tuple(spec["outline"]["start"])
    if math.hypot(cur[0] - start[0], cur[1] - start[1]) > 1e-3:
        raise SystemExit("outline does not close")
    k_sharp, turned = 0.0, 0.0
    for i in range(len(tangents)):
        t_in, t_out = tangents[i - 1][1], tangents[i][0]
        turn = math.atan2(t_in[0] * t_out[1] - t_in[1] * t_out[0],
                          t_in[0] * t_out[0] + t_in[1] * t_out[1])
        if abs(turn) > 1e-3:
            k_sharp += math.tan(turn / 2)
            turned += turn
    return pts, perim, k_sharp + (2 * math.pi - turned) / 2


def glyph_polys(glyphs, entry):
    """Polygons of one placed glyph in model mm (x right, y up, seen from
    the front). The back face is laid out as its viewer sees it, so its x
    is mirrored here."""
    face, ch, slot, x, y, rot, em = entry
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    flip = -1.0 if face == 1 else 1.0
    out = []
    for pl in glyphs[ch]["polys"]:
        pts = [(flip * (x + (px * ca - py * sa) * em),
                y + (px * sa + py * ca) * em) for px, py in pl["p"]]
        pts = simplify(pts, SIMPLIFY_MM)
        if area(pts) < 0:
            pts.reverse()
        out.append((pl["d"], pts))
    return out


def chunks(polys):
    out, cur, n = [], [], 0
    for p in polys:
        if cur and n + len(p) > LINE_CAP:
            out.append(cur)
            cur, n = [], 0
        cur.append(p)
        n += len(p)
    if cur:
        out.append(cur)
    return out


def overlap(a, b):
    ax0, ax1 = min(p[0] for p in a), max(p[0] for p in a)
    ay0, ay1 = min(p[1] for p in a), max(p[1] for p in a)
    bx0, bx1 = min(p[0] for p in b), max(p[0] for p in b)
    by0, by1 = min(p[1] for p in b), max(p[1] for p in b)
    if ax1 < bx0 or bx1 < ax0 or ay1 < by0 or by1 < ay0:
        return False
    return any(inside(p, b) for p in a) or any(inside(p, a) for p in b)


# ---- build the tables ---------------------------------------------------

def rgb(h):
    return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16))


def build(spec, glyphs):
    params = spec["params"]
    finish = {"front": spec["front"]["finish"], "back": "deboss"}
    outline, perim, corner_k = outline_geometry(spec)
    clear = params["edge_ch"] + EDGE_CLEAR_MM

    groups = {}
    for entry in spec["glyphs"]:
        face = "front" if entry[0] == 0 else "back"
        slot = entry[2] if finish[face] == "inlay" else 0
        for level, pts in glyph_polys(glyphs, entry):
            groups.setdefault((face, level, slot), []).append(pts)

    worst = 1e9
    for (face, level, slot), polys in groups.items():
        for pts in polys:
            for p in pts:
                if not inside(p, outline):
                    raise SystemExit("lettering leaves the %s face at "
                                     "(%.2f, %.2f)" % (face, p[0], p[1]))
                d = min(seg_dist(p, outline[i - 1], outline[i])
                        for i in range(len(outline)))
                worst = min(worst, d)
    if groups and worst < clear:
        raise SystemExit("lettering comes within %.2f mm of the face edge; "
                         "%.2f mm is needed to clear the chamfer"
                         % (worst, clear))

    art, removed, ink, ink_bodies = [], 0.0, 0.0, 0
    for (face, level, slot) in sorted(groups, key=lambda k: (k[0] != "front",
                                                             k[1], k[2])):
        polys = groups[(face, level, slot)]
        depth = params["inlay_d" if finish[face] == "inlay" else "deboss_d"]
        sign = 1.0 if level % 2 == 0 else -1.0
        for n, part in enumerate(chunks(polys), start=1):
            for i in range(len(part)):
                for j in range(i):
                    if overlap(part[i], part[j]):
                        raise SystemExit("two outlines overlap in one sketch "
                                         "(%s, level %d)" % (face, level))
            kind = (("ink_" + ROLES[slot]) if finish[face] == "inlay"
                    else "engrave")
            tail = ("" if level == 0 else "_eyes" if level == 1 else "_isles")
            art.append(("%s_%s%s_%d" % (kind, face, tail, n), face, slot,
                        level, part))
            a = sum(area(p) for p in part)
            removed += sign * a * depth
            if finish[face] == "inlay":
                ink += sign * a * depth
                if sign > 0:
                    ink_bodies += len(part)

    used = {"depth", "edge_ch"}
    if spec["shape"] == "slab":
        used |= {"letter_h", "letter_w", "leg_w", "bar_t", "corner_r"}
    for _, face, _, _, _ in art:
        used.add("inlay_d" if finish[face] == "inlay" else "deboss_d")
    table = [(k, float(params[k]), PARAM_NOTES[k])
             for k in PARAM_NOTES if k in used]

    expect = {
        "size_mm": (float(params["letter_w"]), float(params["letter_h"]),
                    float(params["depth"])),
        "outline_area_mm2": round(abs(area(outline)), 3),
        "outline_perimeter_mm": round(perim, 3),
        "outline_corner_k": round(corner_k, 5),
        "body_removed_mm3": round(removed, 3),
        "ink_mm3": round(ink, 3),
        "ink_bodies": ink_bodies,
    }
    colours = {"body": rgb(spec["colours"]["body"]),
               "slots": [rgb(c) for c in spec["colours"]["slots"]]}
    return {"params": table, "art": art, "expect": expect, "finish": finish,
            "colours": colours, "clearance": worst if groups else None}


# ---- write the author script ---------------------------------------------

HEADER = '''"""Standing letter H, design '{design}' ({shape} blank).

GENERATED by make_letter_h.py from {spec_name}. Do not edit: change the
design on the page (or the spec), then regenerate. The data tables come
from the spec; the build logic after them is letter_h_part.py, verbatim.

A desk present for a developer promoted from grade I to grade H. A
slab-serif I turned a quarter turn is an H, so the block reads H on its
legs and I on its side.
{words}
Built lying on its back, which is also the print orientation: outline on
the XY plane, extruded up by `depth`, front face on top. Run in an EMPTY
document. {summary}
"""
import math

import adsk.core
import adsk.fusion

from fusionhelper.buildkit import BuildCtx

FH_ATTEMPT = 1
FH_OPTS = {{
    "liveness_budget_s": 300,   # cover every parameter
    "max_bodies": {max_bodies},
}}
INTERFERENCE_ALLOWED = []
CLEARANCES = []
EXPECT_DEAD = []

DESIGN = {design!r}
SHAPE = {shape!r}
FINISH = {finish!r}
COLOURS = {colours!r}
'''


def fmt_pts(pts, indent):
    out, line = [], indent
    for x, y in pts:
        tok = "(%s, %s), " % (("%.3f" % x).rstrip("0").rstrip("."),
                              ("%.3f" % y).rstrip("0").rstrip("."))
        tok = tok.replace("(-0,", "(0,").replace(" -0)", " 0)")
        if len(line) + len(tok) > 79:
            out.append(line.rstrip())
            line = indent
        line += tok
    out.append(line.rstrip())
    return "\n".join(out)


def emit(spec, spec_name, data):
    lines_total = sum(len(p) for row in data["art"] for p in row[4])
    words = []
    for face in ("front", "back"):
        for key, label in (("bar", "crossbar"), ("top", "top line as an I"),
                           ("bottom", "bottom line as an I")):
            if spec[face].get(key):
                words.append("  %-5s %-20s %s" % (face, label, spec[face][key]))
    words_block = ("\nLettering (JetBrains Mono ExtraBold, SIL OFL 1.1):\n"
                   + "\n".join(words) + "\n") if words else ""
    summary = ("%d lettering sketches, %d sketch lines, %d colour bodies."
               % (len(data["art"]), lines_total, data["expect"]["ink_bodies"]))
    out = [HEADER.format(
        design=spec.get("preset", "custom"), shape=spec["shape"],
        spec_name=spec_name, words=words_block.replace('"""', "'''"),
        summary=summary, max_bodies=max(60, data["expect"]["ink_bodies"] + 20),
        finish=data["finish"], colours=data["colours"])]

    out.append("\n# ---- parameter table (mm): name, value, comment ----")
    out.append("PARAMS = (")
    for name, value, note in data["params"]:
        out.append("    (%r, %r, %r)," % (name, value, note))
    out.append(")")

    out.append("\n# ---- closed-form expectations the build is checked against ----")
    out.append("EXPECT = {")
    for k, v in data["expect"].items():
        out.append("    %r: %r," % (k, v))
    out.append("}")

    out.append("\n# ---- outline, as (kind, mid, end): 'L' is a line to end "
               "(mid repeats end), 'A' a\n# three-point arc through mid to "
               "end. The slab blank is built from parameters\n# instead and "
               "does not read this.")
    out.append("OUTLINE_START = %r" % (tuple(float(v) for v in spec["outline"]["start"]),))
    out.append("OUTLINE_SEGS = (")
    for seg in spec["outline"]["segs"]:
        seg = [seg[0]] + [float(v) for v in seg[1:]]
        if seg[0] == "L":
            out.append("    ('L', (%r, %r), (%r, %r)),"
                       % (seg[1], seg[2], seg[1], seg[2]))
        else:
            out.append("    ('A', (%r, %r), (%r, %r)),"
                       % (seg[1], seg[2], seg[3], seg[4]))
    out.append(")")

    out.append("\n# ---- lettering: (sketch name, face, colour slot, nesting "
               "level, polygons) ----")
    out.append("ART: tuple = (")
    for name, face, slot, level, polys in data["art"]:
        out.append("    (%r, %r, %d, %d, (" % (name, face, slot, level))
        for p in polys:
            out.append("        (")
            out.append(fmt_pts(p, "            "))
            out.append("        ),")
        out.append("    )),")
    out.append(")")

    part = (HERE / "letter_h_part.py").read_text(encoding="utf-8")
    return "\n".join(out) + "\n" + part


def main():
    spec_path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    if spec.get("v") != 1:
        raise SystemExit("unknown spec version %r" % spec.get("v"))
    glyphs = json.loads((HERE / "glyphs.json").read_text(encoding="utf-8"))
    for entry in spec["glyphs"]:
        if entry[1] not in glyphs["glyphs"]:
            raise SystemExit("no glyph for %r" % entry[1])
    data = build(spec, glyphs["glyphs"])
    dest = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "letter_h_author.py"
    dest.write_text(emit(spec, spec_path.name, data), encoding="utf-8",
                    newline="\n")
    print("wrote %s: design '%s', %s blank"
          % (dest.name, spec.get("preset"), spec["shape"]))
    print("  parameters: " + ", ".join("%s=%g" % (n, v)
                                       for n, v, _ in data["params"]))
    for name, face, slot, level, polys in data["art"]:
        print("  %-28s %2d outlines, %3d lines"
              % (name, len(polys), sum(len(p) for p in polys)))
    if data["clearance"] is not None:
        print("  lettering stays %.2f mm inside the face edge"
              % data["clearance"])
    e = data["expect"]
    print("  expect: %.1f mm3 off the body, %.1f mm3 of colour in %d bodies"
          % (e["body_removed_mm3"], e["ink_mm3"], e["ink_bodies"]))


if __name__ == "__main__":
    main()
