"""Where each part of the sail lamp sits in the assembled lamp.

Pure Python, no adsk. Lengths are millimetres. Every part is built in the
orientation it prints in; place() gives the one rigid move that takes it from
those coordinates to the hull's (hull_geom.py: x from the stern to the bow, y
to port, z up from the bed).
"""
import itertools

import hull_geom
import sail_geom

PARTS = ("hull", "deck", "boom", "frame", "hat")
MIN_BOOM_HULL = 0.5              # the boom's forward end to the hull's side, which it passes over near the bow
DECK_HULL = (0.05, 0.15)         # the deck's edge to the hull: lid_fit is 0.1 mm, all round


def place(part, spec):
    """The move as three rows (r, r, r, t): a turn, then a shift in mm."""
    (ux, uy), (vx, vy) = hull_geom.sail_axis(spec)
    x, y = hull_geom.to_hull(spec, 0.0, 0.0)               # the mast
    if part == "hull":
        return (1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0)
    if part == "deck":
        return (1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, spec["hull_h"] - spec["lid_t"])
    if part == "frame":
        # it prints on its back: +X along the sail, +Y up the mast, +Z out of
        # the open side, which faces -v
        _w, tall, deep = sail_geom.frame_bbox(spec)
        return ((ux, 0.0, -vx, x + vx * deep / 2), (uy, 0.0, -vy, y + vy * deep / 2),
                (0.0, 1.0, 0.0, spec["hull_h"] + tall))
    seat = spec["hull_h"] + spec["plinth_h"]               # the plinth's top
    lift = {"boom": seat, "hat": seat + spec["boom_h"] - spec["skirt"]}[part]
    return (ux, vx, 0.0, x), (uy, vy, 0.0, y), (0.0, 0.0, 1.0, lift)


def bodies(spec):
    """Every body as (part, name, its lowest point as it prints, colour). The
    hat's pieces are numbered from the bed up, as its own build names them."""
    rows = [("hull", "hull_under", 0.0, "white"), ("hull", "hull_topsides", spec["wl"], "white"),
            ("deck", "deck", 0.0, "white"), ("boom", "boom", 0.0, "black"), ("frame", "frame", 0.0, "black")]
    count = {"band": 0, "sail": 0}
    for z0, _z1, kind in sail_geom.band_table(spec):
        name, colour = ("band", "black") if kind == "dark" else ("sail", "clear")
        count[name] += 1
        rows.append(("hat", "%s_%02d" % (name, count[name]), z0, colour))
    return rows


def components(spec):
    """Each part's component in the lamp's document, as {part: its bodies'
    names}, in the order of PARTS."""
    rows = bodies(spec)
    return dict((part, tuple(row[1] for row in rows if row[0] == part)) for part in PARTS)


def bolts(spec):
    """Every bolt as (body below, body above, x, y, height where they meet)."""
    holes, deck = hull_geom.lid_holes(spec), spec["hull_h"]
    return ([("hull_under", "deck", x, y, deck - spec["lid_t"]) for x, y in holes["deck_pilots"]]
            + [("deck", "frame") + tuple(holes["mast_bolt"]) + (deck,)]
            + [("deck", "boom", x, y, deck + spec["plinth_h"]) for x, y in holes["boom_bolts"]])


def _print_box(part, spec):
    """The part's box as it prints: the (low, high) of each axis."""
    if part == "frame":
        w, tall, deep = sail_geom.frame_bbox(spec)
        return (-w / 2, w / 2), (-tall, 0.0), (0.0, deep)
    length, width, height = {"boom": (spec["boom_l"], spec["boom_w"], spec["boom_h"]),
                             "hat": sail_geom.hat_bbox(spec)}[part]
    return (-length / 2, length / 2), (-width / 2, width / 2), (0.0, height)


def bbox(spec):
    """Size of the assembled lamp. The sail's parts count as their boxes; the
    deck lies inside the hull."""
    length, width, height = hull_geom.expect(spec)["hull_bbox_mm"]
    points = [(0.0, -width / 2, 0.0), (length, width / 2, height)]
    for part in ("boom", "frame", "hat"):
        m = place(part, spec)
        for p in itertools.product(*_print_box(part, spec)):
            points.append(tuple(sum(r * c for r, c in zip(row, p)) + row[3] for row in m))
    return tuple(max(axis) - min(axis) for axis in zip(*points))


def check(spec):
    """What stops the lamp being built: whatever stops one of its parts."""
    return sail_geom.check(spec) + hull_geom.check(spec)
