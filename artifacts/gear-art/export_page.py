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


def main(out_path):
    sun, planet = G.SUN_N, G.PLANET_N
    speed = {"sun": 1.0, "ring": -sun / G.RING_INT_N}
    for i in (1, 2, 3):
        speed["planet_%d" % i] = -sun / planet
    for nm in G.SATS:
        speed[nm] = -speed["ring"] * G.RING_EXT_N / D.GEARS[nm]["N"]
    speed["gear_b2"] = (-speed["gear_b"] * D.GEARS["gear_b"]["N"]
                        / D.GEARS["gear_b2"]["N"])
    speed["pinion"] = speed["gear_d"]
    speed["slow_wheel"] = (-speed["pinion"] * D.GEARS["pinion"]["N"]
                           / D.GEARS["slow_wheel"]["N"])

    tone = {"sun": "hi", "ring": "steel", "slow_wheel": "hi", "pinion": "hi"}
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
            poly = spur(g, "key" if nm == "sun" else "round")
        gears.append(dict(id=nm, layer=g["layer"],
                          c=[round(v, 3) for v in g["c"]],
                          speed=round(speed[nm], 6),
                          tone=tone.get(nm, "brass"), rings=rings(poly)))

    nt = G.Nautilus(G.NAUT_N, G.NAUT_RATIO)
    c1, c2 = D.NAUT["c1"], D.NAUT["c2"]
    holes = [Point(x, y).buffer(r) for x, y, r in D.NAUT["holes"]]
    n1 = Polygon(D.NAUT1).difference(
        unary_union(holes + [Point(0, 0).buffer(D.BORE_R)]))
    n2 = Polygon(D.NAUT2).difference(
        unary_union(holes + [Polygon(D.HEX_HOLE)]))
    layout = dict(
        plateR=D.PLATE_R, rimR=D.RIM_IN_R, capR=D.CAP_R, gears=gears,
        naut=dict(a=round(nt.a, 5), k=round(nt.k, 7), cd=round(nt.cd, 5),
                  lam=round(math.atan2(c2[1] - c1[1], c2[0] - c1[0]), 6),
                  thPose=math.pi, c1=list(c1), c2=list(c2),
                  r1=rings(n1), r2=rings(n2)),
        bridge=rings(Polygon(D.BRIDGE))[0],
        caps=[list(c) for c in D.CAPS_L1 + D.CAPS_L2],
        capsHigh=len(D.CAPS_L2),
        planetPosts=[list(c) for c in D.PLANET_POSTS],
    )
    blob = json.dumps(layout, separators=(",", ":"))
    if "</script" in blob:
        raise SystemExit("layout JSON would break out of its script tag")
    page = (HERE / "page_template.html").read_text(encoding="utf-8")
    if page.count("@@LAYOUT@@") != 1:
        raise SystemExit("page_template.html must hold the layout marker once")
    Path(out_path).write_text(page.replace("@@LAYOUT@@", blob),
                              encoding="utf-8", newline="\n")
    print("wrote %s (%d bytes)" % (out_path, len(page) + len(blob)))


if __name__ == "__main__":
    main(sys.argv[1])
