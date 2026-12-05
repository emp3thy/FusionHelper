"""Build the comparison page: the current design beside three alternatives.

    python artifacts/gear-art/export_alts.py <out.html>

Reads gearart_data.py (the current revision 3 proposal), builds the three
alternatives from alt_layouts.py, and writes the page from
alts_template.html plus gear-layouts.json beside it (the gear outlines,
which the page fetches). Exits non-zero if any alternative fails its
checks.
"""
import json
import math
import sys
from pathlib import Path

from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import alt_layouts  # noqa: E402
import export_page as E  # noqa: E402
import gearart_data as D  # noqa: E402
import gen_layout as G  # noqa: E402

DATA_FILE = "gear-layouts.json"     # published beside the page
LAYER = ("back", "middle", "front")
TONES = {"a": ("brass", "hi", "pale"), "b": ("cu", "cuhi", "cupale")}


def naut_entry(nt, c1, c2, r1, r2, speed, train, ids):
    return dict(a=round(nt.a, 5), k=round(nt.k, 7), cd=round(nt.cd, 5),
                lam=round(math.atan2(c2[1] - c1[1], c2[0] - c1[0]), 6),
                thPose=math.pi, speed=round(speed, 6), train=train,
                c1=list(c1), c2=list(c2), r1=r1, r2=r2, ids=ids)


def current():
    """The revision 3 proposal, in the page's layout schema."""
    tone = {"sun": "hi", "ring": "steel", "slow_wheel": "hi", "pinion": "hi",
            "crown": "pale", "pinion3": "pale", "gear_e": "cuhi"}
    gears = []
    for nm, g in D.GEARS.items():
        if nm == "ring":
            cuts = [E.turned(Polygon(g["space"]), k, g["N"])
                    for k in range(g["N"])]
            cuts += [E.turned(Polygon(g["space_int"]), k, g["N_int"])
                     for k in range(g["N_int"])]
            poly = G.disc(g["tip"]).difference(
                G.disc(g["tip_int"])).difference(unary_union(cuts))
        else:
            poly = E.spur(g, "key" if nm in ("sun", "gear_e") else "round")
        gears.append(dict(id=nm, layer=g["layer"], train=g["train"],
                          c=[round(v, 3) for v in g["c"]],
                          speed=round(g["speed"], 6),
                          tone=tone.get(nm, "cu" if g["train"] == "b"
                                        else "brass"),
                          rings=E.rings(poly)))
    nt = G.Nautilus(G.NAUT_N, G.NAUT_RATIO)
    holes = [Point(x, y).buffer(r) for x, y, r in D.NAUT["holes"]]
    n1 = Polygon(D.NAUT1).difference(
        unary_union(holes + [Polygon(D.HEX_HOLE)]))
    n2 = Polygon(D.NAUT2).difference(
        unary_union(holes + [Point(0, 0).buffer(D.BORE_R)]))
    sp = {nm: abs(g["speed"]) for nm, g in D.GEARS.items()}

    def row(label, teeth, ids, train, layer, speed=None, swing=False):
        return dict(label=label, teeth=teeth, ids=ids, train=train,
                    layer=layer, speed=sp[ids[0]] if speed is None else speed,
                    swing=swing)

    rows = [
        row("Sun, on motor A", "18", ["sun"], "a", "back"),
        row("Planets, three", "21", ["planet_1", "planet_2", "planet_3"],
            "a", "back"),
        row("Ring", "60 in, 72 out", ["ring"], "a", "back"),
        row("Gear A", "39", ["gear_a"], "a", "back"),
        row("Gear H", "20", ["gear_h"], "a", "back"),
        row("Gear B", "19", ["gear_b"], "a", "back"),
        row("Gear B2", "29", ["gear_b2"], "a", "back"),
        row("Gear D, with pinion", "30 + 12", ["gear_d", "pinion"], "a",
            "back"),
        row("Slow wheel, with pinion", "48 + 12", ["slow_wheel", "pinion3"],
            "a", "middle"),
        row("Crown", "92", ["crown"], "a", "front"),
        row("Gear E, on motor B", "16", ["gear_e"], "b", "back"),
        row("Gear F", "36", ["gear_f"], "b", "back"),
        row("Gear J", "14", ["gear_j"], "b", "back"),
        row("Gear M", "22", ["gear_m"], "b", "back"),
        row("Gear G", "15", ["gear_g"], "b", "back"),
        row("Gear C, with hex hub", "26", ["gear_c"], "b", "back"),
        row("Gear K", "38", ["gear_k"], "b", "back"),
        row("Nautilus, on gear C", "35", ["nautilus_1"], "b", "middle",
            sp["gear_c"]),
        row("Nautilus, driven", "35", ["nautilus_2"], "b", "middle",
            sp["gear_c"], swing=True),
    ]
    return dict(
        key="current", title="Current",
        gears=gears,
        nauts=[dict(naut_entry(nt, D.NAUT["c1"], D.NAUT["c2"], E.rings(n1),
                               E.rings(n2), D.GEARS["gear_c"]["speed"], "b",
                               ["nautilus_1", "nautilus_2"]),
                    layer=2, tone="cuhi")],
        fixed=[E.rings(Polygon(D.BRIDGE))[0], E.rings(Polygon(D.STRAP))[0]],
        caps=[[list(c) for c in spots]
              for spots in (D.CAPS_L1, D.CAPS_L2, D.CAPS_L3)],
        screws=[list(c) for c in D.PLANET_POSTS + D.STRAP_POSTS],
        motors=dict(a=[0.0, 0.0], b=list(D.DRIVE_B["c"])),
        rows=rows,
        stats=dict(gears=21, a=12, b=9, lo=12, hi=92, big=141),
    )


def alternative(d):
    gears = []
    for x in d.g.values():
        if x["kind"] == "ring":
            tone = "steel" if x["train"] == "a" else "cudk"
        else:
            tone = TONES[x["train"]][max(x["layers"]) - 1]
        gears.append(dict(id=x["name"], layer=max(x["layers"]),
                          train=x["train"],
                          c=[round(v, 3) for v in x["c"]],
                          speed=round(x["speed"], 6), tone=tone,
                          rings=E.rings(d.poly(x))))
    rows, seen = [], {}
    for x in d.g.values():
        if x["pinion"]:
            continue
        riders = [o for o in d.g.values()
                  if o["pinion"] and o["c"] == x["c"]]
        if x["kind"] == "ring":
            teeth = ("%d in, %d out" % (x["N_int"], x["N"])
                     if x["spec"] is not None else "%d, inside" % x["N_int"])
        else:
            teeth = " + ".join([str(x["N"])] + [str(o["N"]) for o in riders])
        key = (x["label"], x["train"])
        if x["name"] in d.planet_names and key in seen:
            rows[seen[key]]["ids"].append(x["name"])
            continue
        seen[key] = len(rows)
        rows.append(dict(label=x["label"], teeth=teeth,
                         ids=[x["name"]] + [o["name"] for o in riders],
                         train=x["train"], layer=LAYER[min(x["layers"]) - 1],
                         speed=round(abs(x["speed"]), 6), swing=False))
    rows.sort(key=lambda r: r["train"])
    counts = d.counts()
    teeth = d.teeth()
    big = max((x["r_out"] if x["kind"] == "ring" else x["spec"]["tip"])
              for x in d.g.values())
    return dict(
        key=d.key, title=d.title, gears=gears, nauts=[],
        fixed=[E.rings(f)[0] for f in d.fixed],
        caps=d.caps(), screws=[],
        motors={t: [round(v, 2) for v in c] for t, c in d.motors.items()},
        rows=rows,
        stats=dict(gears=counts["a"] + counts["b"], a=counts["a"],
                   b=counts["b"], lo=teeth[0], hi=teeth[-1],
                   big=int(round(2 * big))),
    )


def main(out_path):
    built, ok = alt_layouts.main(["export"])
    if not ok:
        raise SystemExit("an alternative failed its checks; page not built")
    layouts = [current()] + [alternative(d) for d in built]
    blob = json.dumps(dict(plateR=D.PLATE_R, rimR=D.RIM_IN_R, capR=D.CAP_R,
                           designs=layouts), separators=(",", ":"))
    out = Path(out_path)
    page = (HERE / "alts_template.html").read_text(encoding="utf-8")
    if DATA_FILE not in page:
        raise SystemExit("alts_template.html must fetch %s" % DATA_FILE)
    out.write_text(page, encoding="utf-8", newline="\n")
    (out.parent / DATA_FILE).write_text(blob, encoding="utf-8", newline="\n")
    print("wrote %s (%d bytes) and %s (%d bytes)"
          % (out, len(page), DATA_FILE, len(blob)))
    for lay in layouts:
        print("  %-10s %s" % (lay["key"], lay["stats"]))


if __name__ == "__main__":
    main(sys.argv[1])
