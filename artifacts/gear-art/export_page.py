"""Build the interactive preview page from the generated layout.

    python artifacts/gear-art/export_page.py <out.html>

Reads gearart_data.py (run gen_layout.py first) and page_template.html,
and writes one self-contained HTML file with the gear outlines inlined
as JSON. The page is what gets published as the design artifact.
"""
import json
import math
import sys
from pathlib import Path

from shapely import affinity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import gearart_data as D  # noqa: E402
import gen_layout as G  # noqa: E402


def rings(poly, tol=0.03):
    poly = poly.simplify(tol)
    out = []
    for r in [poly.exterior] + list(poly.interiors):
        flat = []
        for x, y in list(r.coords)[:-1]:
            flat += [round(x, 2), round(y, 2)]
        out.append(flat)
    return out


def turned(poly, k, n):
    return affinity.rotate(poly, 360.0 * k / n, origin=(0, 0))


def spur(g, bore):
    sp = Polygon(g["space"])
    cuts = [turned(sp, k, g["N"]) for k in range(g["N"])]
    cuts += [Polygon(w) for w in g["windows"]]
    cuts += [Point(x, y).buffer(r) for x, y, r in g["holes"]]
    cuts.append(Polygon(D.KEY_HOLE) if bore == "key"
                else Point(0, 0).buffer(D.BORE_R))
    return G.disc(g["tip"]).difference(unary_union(cuts))


def back_svg():
    """Rear housing drawn to scale, seen from the front through the plate
    (same way round as the dial), with numbered callouts for the legend."""
    h = D.HOUSING
    ex, ey = D.DRIVE_B["c"]
    y0 = h["bay"][1]

    def pts(points):
        return " ".join("%.1f,%.1f" % (x, -y) for x, y in points)

    def motor(x, y, deg):
        return ('<g transform="translate(%.1f %.1f) rotate(%.1f)">'
                '<rect class="bk-motor" x="-6" y="-5" width="12" height="10"'
                ' rx="1"/><circle class="bk-shaft" r="1.6"/></g>'
                % (x, -y, -deg))

    def tag(n, x, y):
        return ('<g class="bk-num" transform="translate(%.1f %.1f)">'
                '<circle r="6.5"/><text y="0.4">%d</text></g>' % (x, -y, n))

    out = ['<svg class="back" viewBox="-134 -134 268 268" role="img" '
           'aria-label="Rear housing layout, to scale: motor A at the '
           'centre, motor B at the left, a wire channel between them, and '
           'a control bay along the bottom with two knobs, two switches '
           'and a USB-C socket on its underside.">',
           '<circle class="bk-plate" r="%.1f"/>' % D.PLATE_R,
           '<circle class="bk-hint" r="%.1f"/>' % D.GEARS["ring"]["tip"],
           '<polygon class="bk-house" points="%s"/>' % pts(h["outline"]),
           motor(0, 0, 0), motor(ex, ey, D.DRIVE_B["pod_deg"]),
           '<circle class="bk-key" cx="0" cy="-24" r="4.5"/>',
           '<rect class="bk-key" x="-2.3" y="-33" width="4.6" height="9"/>']
    # parts hang from the bay's underside, so they show below its edge
    drop = {"knob": (8.0, 12.0), "dir": (2.0, 9.0), "usb": (5.0, 3.0)}
    for nm, (x, _z, _hx, _hz) in h["controls"].items():
        hw, length = drop[nm.split("_")[0]]
        out.append('<rect class="bk-ctl" x="%.1f" y="%.1f" width="%.1f" '
                   'height="%.1f" rx="1"/>' % (x - hw, -y0, 2 * hw, length))
    cx = h["controls"]
    out += [tag(1, 15, 13), tag(2, ex, ey + 15),
            tag(3, ex / 2.0, ey / 2.0 + 12), tag(4, 0, -72),
            tag(5, cx["knob_a"][0], y0 - 21), tag(5, cx["knob_b"][0], y0 - 21),
            tag(6, cx["dir_a"][0] + 5, y0 - 18),
            tag(6, cx["dir_b"][0] - 5, y0 - 18),
            tag(7, 0, y0 - 12), tag(8, 14, 33), '</svg>']
    return "".join(out)


def main(out_path):
    tone = {"sun": "hi", "ring": "steel", "slow_wheel": "hi", "pinion": "hi",
            "crown": "pale", "pinion3": "pale", "gear_e": "cuhi"}
    gears = []
    for nm, g in D.GEARS.items():
        if nm == "ring":
            cuts = [turned(Polygon(g["space"]), k, g["N"])
                    for k in range(g["N"])]
            cuts += [turned(Polygon(g["space_int"]), k, g["N_int"])
                     for k in range(g["N_int"])]
            poly = G.disc(g["tip"]).difference(
                G.disc(g["tip_int"])).difference(unary_union(cuts))
        else:
            poly = spur(g, "key" if nm in ("sun", "gear_e") else "round")
        gears.append(dict(id=nm, layer=g["layer"], train=g["train"],
                          n=g["N"], c=[round(v, 3) for v in g["c"]],
                          speed=round(g["speed"], 6),
                          tone=tone.get(nm, "cu" if g["train"] == "b"
                                        else "brass"),
                          rings=rings(poly)))

    nt = G.Nautilus(G.NAUT_N, G.NAUT_RATIO)
    c1, c2 = D.NAUT["c1"], D.NAUT["c2"]
    holes = [Point(x, y).buffer(r) for x, y, r in D.NAUT["holes"]]
    n1 = Polygon(D.NAUT1).difference(
        unary_union(holes + [Polygon(D.HEX_HOLE)]))
    n2 = Polygon(D.NAUT2).difference(
        unary_union(holes + [Point(0, 0).buffer(D.BORE_R)]))
    layout = dict(
        plateR=D.PLATE_R, rimR=D.RIM_IN_R, capR=D.CAP_R, gears=gears,
        naut=dict(a=round(nt.a, 5), k=round(nt.k, 7), cd=round(nt.cd, 5),
                  lam=round(math.atan2(c2[1] - c1[1], c2[0] - c1[0]), 6),
                  thPose=math.pi, speedC=round(D.GEARS["gear_c"]["speed"], 6),
                  c1=list(c1), c2=list(c2), r1=rings(n1), r2=rings(n2)),
        bridge=rings(Polygon(D.BRIDGE))[0],
        strap=rings(Polygon(D.STRAP))[0],
        caps=[[list(c) for c in spots]
              for spots in (D.CAPS_L1, D.CAPS_L2, D.CAPS_L3)],
        screws=[list(c) for c in D.PLANET_POSTS + D.STRAP_POSTS],
    )
    blob = json.dumps(layout, separators=(",", ":"))
    if "</script" in blob:
        raise SystemExit("layout JSON would break out of its script tag")
    page = (HERE / "page_template.html").read_text(encoding="utf-8")
    for mark in ("@@LAYOUT@@", "@@BACK_SVG@@"):
        if page.count(mark) != 1:
            raise SystemExit("page_template.html must hold %s once" % mark)
    page = page.replace("@@BACK_SVG@@", back_svg())
    Path(out_path).write_text(page.replace("@@LAYOUT@@", blob),
                              encoding="utf-8", newline="\n")
    print("wrote %s (%d bytes)" % (out_path, len(page) + len(blob)))


if __name__ == "__main__":
    main(sys.argv[1])
