"""Extract flattened glyph outlines from JetBrains Mono ExtraBold.

Writes glyphs.json next to the author script: for each character the
advance and its contours as closed polygons in em units, each tagged with
its nesting depth (0 = ink outline, 1 = counter, 2 = island inside a
counter). The design page (via design/glyphs.js, written alongside) and the
Fusion generator both read this table, so what the page shows is what gets
cut.

JetBrains Mono is licensed under the SIL Open Font License 1.1.

Usage: python tools/extract_glyphs.py [path/to/JetBrainsMono-ExtraBold.ttf]
"""
import json
import sys
from pathlib import Path

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

FONT = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-ExtraBold.ttf"
EXTRA = "→←·✓█…—×≤≥≠λ"
TOL_EM = 0.0015            # flattening chord error, em


def flatten_q(p0, p1, p2, out, tol):
    # error of a quadratic vs its chord ~ |p0 - 2 p1 + p2| / 4
    dx, dy = p0[0] - 2 * p1[0] + p2[0], p0[1] - 2 * p1[1] + p2[1]
    n = max(1, int((((dx * dx + dy * dy) ** 0.5) / (4 * tol)) ** 0.5 + 0.999))
    for i in range(1, n + 1):
        t = i / n
        a, b, c = (1 - t) ** 2, 2 * t * (1 - t), t * t
        out.append((a * p0[0] + b * p1[0] + c * p2[0],
                    a * p0[1] + b * p1[1] + c * p2[1]))


def contours(font, glyph_name, upm):
    pen = DecomposingRecordingPen(font.getGlyphSet())
    font.getGlyphSet()[glyph_name].draw(pen)
    polys, cur = [], []
    for op, args in pen.value:
        if op == "moveTo":
            cur = [args[0]]
        elif op == "lineTo":
            cur.append(args[0])
        elif op == "qCurveTo":
            pts = list(args)
            if pts[-1] is None:        # closed, all off-curve
                raise ValueError("all-off-curve contour in " + glyph_name)
            p0 = cur[-1]
            for i in range(len(pts) - 1):
                ctrl = pts[i]
                if i < len(pts) - 2:
                    nxt = ((ctrl[0] + pts[i + 1][0]) / 2,
                           (ctrl[1] + pts[i + 1][1]) / 2)
                else:
                    nxt = pts[-1]
                seg = []
                flatten_q(p0, ctrl, nxt, seg, TOL_EM * upm)
                cur.extend(seg)
                p0 = nxt
        elif op == "curveTo":
            raise ValueError("cubic outline in " + glyph_name)
        elif op in ("closePath", "endPath"):
            if len(cur) > 2:
                pts = [(x / upm, y / upm) for x, y in cur]
                if abs(pts[0][0] - pts[-1][0]) < 1e-9 and \
                        abs(pts[0][1] - pts[-1][1]) < 1e-9:
                    pts.pop()
                polys.append(pts)
            cur = []
    return polys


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


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else FONT
    font = TTFont(path)
    upm = font["head"].unitsPerEm
    cmap = font.getBestCmap()
    hmtx = font["hmtx"]
    os2 = font["OS/2"]
    glyphs = {}
    for ch in [chr(c) for c in range(32, 127)] + list(EXTRA):
        name = cmap.get(ord(ch))
        if name is None:
            print("missing:", repr(ch))
            continue
        polys = contours(font, name, upm)
        out = []
        for i, p in enumerate(polys):
            depth = sum(1 for j, q in enumerate(polys)
                        if j != i and inside(p[0], q))
            if area(p) < 0:            # store every polygon counter-clockwise
                p = p[::-1]
            out.append({"d": depth,
                        "p": [[round(x, 4), round(y, 4)] for x, y in p]})
        glyphs[ch] = {"adv": round(hmtx[name][0] / upm, 4), "polys": out}
    # vertical stem of 'l' at mid x-height = the thinnest regular stroke
    stem = None
    lpoly = max(glyphs["I"]["polys"], key=lambda g: len(g["p"]))["p"]
    ymid = os2.sCapHeight / upm / 2
    xs = []
    for i in range(len(lpoly)):
        (x0, y0), (x1, y1) = lpoly[i - 1], lpoly[i]
        if (y0 > ymid) != (y1 > ymid):
            xs.append(x0 + (ymid - y0) * (x1 - x0) / (y1 - y0))
    if len(xs) == 2:
        stem = round(abs(xs[1] - xs[0]), 4)
    hy = [y for g in glyphs["-"]["polys"] for _, y in g["p"]]
    meta = {
        "font": "JetBrains Mono ExtraBold",
        "license": "SIL Open Font License 1.1",
        "cap": round(os2.sCapHeight / upm, 4),
        "xh": round(os2.sxHeight / upm, 4),
        "asc": round(max(y for g in glyphs["d"]["polys"] for _, y in g["p"]), 4),
        "desc": round(min(y for g in glyphs["g"]["polys"] for _, y in g["p"]), 4),
        "stem": stem,
        "thin": round(max(hy) - min(hy), 4),
        "tol": TOL_EM,
    }
    dest = Path(__file__).resolve().parent.parent / "glyphs.json"
    text = json.dumps({"meta": meta, "glyphs": glyphs},
                      separators=(",", ":"), ensure_ascii=True)
    dest.write_text(text + "\n", encoding="utf-8")
    # the design page loads the same table as a script, so it also opens
    # from disk without a server
    (dest.parent / "design" / "glyphs.js").write_text(
        "window.H_GLYPHS = " + text.replace("<", "\\u003c") + ";\n",
        encoding="utf-8")
    npts = sum(len(p["p"]) for g in glyphs.values() for p in g["polys"])
    print(meta)
    print("%d glyphs, %d points, %d bytes, max depth %d"
          % (len(glyphs), npts, dest.stat().st_size,
             max(p["d"] for g in glyphs.values() for p in g["polys"])))
    for ch in "ge0@;=%'":
        print(repr(ch), [(p["d"], len(p["p"])) for p in glyphs[ch]["polys"]])


if __name__ == "__main__":
    main()
