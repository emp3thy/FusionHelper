"""Run letter_h_author.py without Fusion, against tools/fake_fusion.py.

    python tools/dry_run.py [author.py] [--png preview.png] [--spec spec.json]

The author script runs unmodified: every expression it gives the kit is
evaluated, every sketch is turned into regions, every cut and join is
applied to a simple solid model, and every check the script makes on
itself (profile counts, closed-form volumes, the face-area test, body
count, bounding box) has to pass. See fake_fusion.py for what this does
and does not prove.

On top of the script's own checks this:
* compares the finished body with the volume the design page reported
  (three independent sums: JavaScript, the script's closed forms, and the
  solid model here);
* draws what was built, both faces in both poses, so mirrored or
  upside-down lettering is visible before anything is printed.
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT.parent.parent))        # repo root, for fusionhelper.buildkit

import fake_fusion  # noqa: E402


def load_author(path):
    spec = importlib.util.spec_from_file_location("letter_h_dry_run", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def hex_colour(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


def shade(rgb, amount):
    """Mix toward white (amount > 0) or black (amount < 0)."""
    goal = 255 if amount > 0 else 0
    return hex_colour([round(c + (goal - c) * abs(amount)) for c in rgb])


def draw(doc, author, png_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as MplPath
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    body = doc.bodies[0]
    inks = doc.bodies[1:]
    mid = max(body.slabs, key=lambda s: s[1] - s[0])[2]          # the outline
    top = body.slabs[-1][2]                                      # front face
    bottom = body.slabs[0][2]                                    # back face
    body_rgb = author.COLOURS["body"]
    slot_of = {}
    for b in inks:
        slot_of[id(b)] = getattr(b.appearance, "slot", 0)

    def pockets(face_geom):
        """Open pockets in a face: its outline filled in, minus what is left."""
        filled = unary_union([Polygon(p.exterior) for p in fake_fusion.polys_of(face_geom)])
        return filled.difference(face_geom)

    front_pockets, back_pockets = pockets(top), pockets(bottom)

    def to_view(x, y, pose, face):
        if pose == "I":                     # tipped clockwise, seen from the front
            x, y = y, -x
        return (-x if face == "back" else x), y

    def patch(geom, pose, face, **kw):
        out = []
        for poly in fake_fusion.polys_of(geom):
            verts, codes = [], []
            for ring in [poly.exterior] + list(poly.interiors):
                pts = [to_view(x * 10, y * 10, pose, face) for x, y in ring.coords]
                verts += pts
                codes += [MplPath.MOVETO] + [MplPath.LINETO] * (len(pts) - 2) + [MplPath.CLOSEPOLY]
            out.append(PathPatch(MplPath(verts, codes), **kw))
        return out

    fig, axes = plt.subplots(1, 4, figsize=(15, 5.2), dpi=130, facecolor="#e9ecef")
    panels = (("front", "H", "front, standing as H"), ("front", "I", "front, on its side as I"),
              ("back", "H", "back, standing as H"), ("back", "I", "back, on its side as I"))
    light_body = sum(body_rgb) > 380
    for ax, (face, pose, title) in zip(axes, panels):
        ax.set_facecolor("#e9ecef")
        for p in patch(mid, pose, face, facecolor=shade(body_rgb, 0.12 if not light_body else -0.12),
                       edgecolor="none"):
            ax.add_patch(p)
        face_geom = top if face == "front" else bottom
        for p in patch(face_geom, pose, face, facecolor=hex_colour(body_rgb), edgecolor="none"):
            ax.add_patch(p)
        pockets = front_pockets if face == "front" else back_pockets
        for p in patch(pockets, pose, face, edgecolor="none",
                       facecolor=shade(body_rgb, 0.38 if not light_body else -0.38)):
            ax.add_patch(p)
        if face == "front":
            for b in inks:
                rgb = author.COLOURS["slots"][slot_of[id(b)]]
                for p in patch(b.slabs[-1][2], pose, face, facecolor=hex_colour(rgb), edgecolor="none"):
                    ax.add_patch(p)
        ax.set_aspect("equal")
        ax.set_xlim(-56, 56)
        ax.set_ylim(-56, 56)
        ax.axis("off")
        ax.set_title(title, fontsize=11, color="#343a40")
    fig.suptitle("What the script built (offline stand-in for Fusion, not a Fusion render)",
                 fontsize=10, color="#6c757d", y=0.04)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(png_path, facecolor=fig.get_facecolor())
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("author", nargs="?", default=str(ROOT / "letter_h_author.py"))
    ap.add_argument("--png")
    ap.add_argument("--spec", help="spec.json the author was generated from")
    args = ap.parse_args()

    doc = fake_fusion.install()
    author = load_author(args.author)
    author.run("")

    # which colour slot each ink body got, for the drawing
    for ap_ in doc.painted:
        if ap_.name.startswith("fh_ink_"):
            ap_.slot = int(ap_.name.rsplit("_", 1)[1])

    body = doc.bodies[0]
    print("dry run: %d parameters, %d sketches, %d features, %d bodies"
          % (len(doc.params), len(doc.sketches), len(doc.features), len(doc.bodies)))
    most = max(doc.sketches, key=lambda s: len(s.curves))
    print("dry run: largest sketch %s, %d curves" % (most.name, len(most.curves)))
    names = [s.name for s in doc.sketches] + [f.name for f in doc.features]
    clash = sorted({n for n in names if names.count(n) > 1})
    if clash:
        raise SystemExit("dry run: FAIL, names used twice: %s" % ", ".join(clash))

    if args.spec:
        report = json.loads(Path(args.spec).read_text(encoding="utf-8"))["report"]
        total = sum(b.volume for b in doc.bodies)
        want = report["volume_cm3"]
        err = abs(total - want) / want
        print("dry run: all bodies %.3f cm3, design page said %.3f (%.2f%% apart)"
              % (total, want, 100 * err))
        if err > 0.01:
            raise SystemExit("dry run: FAIL, volume disagrees with the design page")
    if args.png:
        draw(doc, author, args.png)
        print("dry run: drew %s" % args.png)
    print("dry run: PASS (%s body %.3f cm3)" % (author.DESIGN, body.volume))


if __name__ == "__main__":
    main()
