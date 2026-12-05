"""Detailed layout for the chosen design: Astrolabe (revision 4).

    python artifacts/gear-art/gen_astrolabe.py

Takes the gear layout from alt_layouts.astrolabe() and adds everything
around it: the stack heights, the posts and caps, the two retaining bars,
the outer ring's rail, guide pads and keepers, and the rear housing with
its control bay. Checks all of it and exits non-zero unless every check
passes. Writes:

  astrolabe_data.py   constants for the Fusion part script (not yet written)
  astrolabe.png       front view at the assembled pose

Nothing here touches Fusion.
"""
import math
import pprint
import sys
from pathlib import Path

from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import alt_layouts  # noqa: E402
import gen_layout as G  # noqa: E402

# ---- stack heights (mm, from the back of the plate) ---------------------
PLATE_T, RAIL_H = 3.0, 1.0
GEAR_T, GAP1 = 6.0, 6.0          # layer 1, then air up to layer 2
GEAR2_T, GAP2 = 5.0, 5.0         # layer 2, then air up to layer 3
GEAR3_T = 4.0
FLOAT_G, CAP_T, BAR_T = 0.4, 2.0, 3.0
HEAD_H = 1.65                    # M3 button head
RIM_H = 32.0                     # rim above the plate
Z_L1 = PLATE_T + RAIL_H
Z_P1 = Z_L1 + GEAR_T + FLOAT_G   # tops of the layer-1 posts
Z_L2 = Z_L1 + GEAR_T + GAP1
Z_P2 = Z_L2 + GEAR2_T + FLOAT_G
Z_L3 = Z_L2 + GEAR2_T + GAP2
Z_P3 = Z_L3 + GEAR3_T + FLOAT_G

# ---- outer ring: rail under it, pads round it, keepers over it -----------
# The ring touches the plate only on narrow ridges: one circular ridge
# under it, chamfered to a thin crest, and one upright rib on each of the
# six guide blocks at the rim.
RING_RAIL = (111.9, 113.3)       # the ridge under the ring, at its base
RAIL_CHAMFER = 0.4               # each side: leaves a 0.6 mm crest
PAD_GAP = 0.25                   # radial clearance, rib to ring
RIB_PROUD, RIB_W = 0.35, 1.2     # rib stands this far out of its block
PAD_N, PAD_A0, PAD_HALF_DEG = 6, 30.0, 2.6
PAD_SCREW_R = 119.2
KEEPER_IN_R = 112.5              # keepers overlap the ring down to here

# ---- rear housing --------------------------------------------------------
CAN_R, POD_R = 45.0, 21.0
HOUSING_DEPTH, HOUSING_WALL = 40.0, 2.0
BAY = (-80.0, -92.0, 80.0, -40.0)             # x0, y0, x1, y1
SOCKET_HALF = 12.5                            # motor seat block, half width
PILLAR_R = 4.5
POD_SCREW_OFF = 15.0
BAY_SCREWS = [(75.0, -64.0), (-75.0, -64.0)]
# parts on the bay's underside: x across, z back from the plate, half
# sizes in x and z, then how far the part reaches up into the bay. All
# from memory of typical parts, not measured: a 32 mm square PWM board
# hung from its pot, a 13 mm mini toggle, a 20 x 13 mm USB-C breakout.
CONTROLS = {
    "knob_a": (62.0, 20.0, 16.0, 16.0, 20.0),
    "dir_a": (31.5, 12.0, 6.5, 6.5, 22.0),
    "usb_c": (33.0, 30.0, 10.0, 6.5, 14.0),
    "knob_b": (-62.0, 20.0, 16.0, 16.0, 20.0),
    "dir_b": (-31.5, 12.0, 6.5, 6.5, 22.0),
}
CONTROL_HOLES = {"knob": 3.7, "dir": 3.2, "usb": (4.8, 1.9)}
# second candidate place for the USB-C socket: the bay's right-hand wall.
# y along the wall, z back from the plate, half sizes in y and z, then how
# far the board reaches into the bay. The housing gets both openings.
USB_SIDE = (-50.0, 20.0, 3.5, 10.0, 20.0)
USB_PLUG_LEN = 26.0               # plug body standing out of the socket
# the halo's two candidate patterns (engine decoration settings)
HALO_OPTIONS = {
    "four": dict(spokes=4, spoke_w=4.0, rim=2.6, hub=7.0),
    "six": dict(spokes=6, spoke_w=3.4, rim=4.0, hub=7.0),
}


# Two other ways to carry the ring, laid out for comparison. Neither is
# in the Fusion script. MR63: six small bearings in the gap between ring
# and rim, rolling on the ring's outer edge. 608: four skate bearings on
# posts inside the ring, rolling on a smooth collar added in front of its
# teeth.
MR63 = dict(od=6.0, bore=3.0, width=2.5, ring_out=115.0, gap=0.15)
B608 = dict(od=22.0, bore=8.0, width=7.0, track_r=110.0, gap=0.15,
            post_r=5.5, angles=(60.0, 120.0, 240.0, 300.0))


def halo_variant(d, key):
    """A copy of the halo's gear record with one of the two patterns."""
    x = dict(d.g["b_halo"])
    x.pop("poly", None)
    x["deco"] = dict(HALO_OPTIONS[key])
    return x
# each retaining bar runs post, motor gear, post. Bar A starts on
# satellite 5's post; the other ends are standoffs printed on the plate.
BAR_POSTS = {"a": ("a_s5", G.pol(62.0, 222.0)),
             "b": (G.pol(98.0, 254.0), G.pol(98.0, 286.0))}
STANDOFFS = [p for ends in BAR_POSTS.values() for p in ends
             if not isinstance(p, str)]


def sector(r0, r1, mid_deg, half_deg, n=6):
    a0, a1 = math.radians(mid_deg - half_deg), math.radians(mid_deg + half_deg)
    arc = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    return Polygon([(r1 * math.cos(a), r1 * math.sin(a)) for a in arc]
                   + [(r0 * math.cos(a), r0 * math.sin(a)) for a in arc[::-1]])


def build():
    """(design, structure dict, ok)."""
    d = alt_layouts.astrolabe()
    ok = d.check()
    g = d.g
    lines = []

    def say(text, good=True):
        nonlocal ok
        ok = ok and bool(good)
        lines.append("  %s%s" % (text, "" if good else "   <-- FAIL"))

    ring = g["b_ring"]
    motor = {"a": g["a_drive"]["c"], "b": g["b_drive"]["c"]}
    centre = g["a_centre"]["c"]

    # ---- posts ---------------------------------------------------------
    tall2, tall3 = ["a_s1"], ["b_i5"]             # carry a pinion upward
    plain = [n for n, x in g.items()
             if x["axis"] == "post" and max(x["layers"]) == 1
             and n not in tall2 + tall3 and n != "a_centre"]
    anchors = [p for ends in BAR_POSTS.values() for p in ends
               if isinstance(p, str)]             # bars replace these caps
    caps = [[g[n]["c"] for n in plain if n not in anchors],
            [g[n]["c"] for n in tall2],
            [g[n]["c"] for n in tall3] + [centre]]
    bosses = [(g[n]["c"], G.BOSS_R) for n in plain + tall2 + tall3]
    bosses += [(centre, G.BOSS_R + 1.5)]
    bosses += [(motor[t], G.DRIVE_BOSS_R) for t in "ab"]
    bosses += [(c, G.BOSS_R) for c in STANDOFFS]

    # ---- vertical stack ------------------------------------------------
    for label, top, limit in (
            ("layer-1 caps and keepers", Z_P1 + CAP_T + HEAD_H, Z_L2),
            ("retaining bars", Z_P1 + BAR_T + HEAD_H, Z_L2),
            ("layer-2 cap", Z_P2 + CAP_T + HEAD_H, Z_L3),
            ("front caps", Z_P3 + CAP_T + HEAD_H, PLATE_T + RIM_H)):
        say("%s: screw heads top out at %.2f mm, %.2f below the next thing"
            % (label, top, limit - top), limit - top >= 0.5)

    # ---- bars and their standoffs ---------------------------------------
    rot = d.rotors()
    tight = min(d.gap(("standoff", c, 0.0, G.BOSS_R, ()), r)
                for c in STANDOFFS for r in rot if 1 in r[4])
    say("%d bar standoffs clear the back-layer gears by %.2f mm"
        % (len(STANDOFFS), tight), tight >= 1.0)
    bar_screws = [g[n]["c"] for n in anchors] + STANDOFFS

    # ---- outer ring ----------------------------------------------------
    r_out = ring["r_out"]
    root = ring["spec_int"]["root"]
    say("ring band is %.2f mm of solid plastic outside its teeth"
        % (r_out - root), r_out - root >= 5.0)
    say("rail sits %.2f mm outside the tooth roots and %.2f inside the "
        "ring's edge" % (RING_RAIL[0] - root, r_out - RING_RAIL[1]),
        RING_RAIL[0] - root >= 1.0 and r_out - RING_RAIL[1] >= 1.0)
    # the ring hangs on its lower pads. It must touch them before any
    # mesh closes up: radial play of a mesh = total backlash / (2 tan pa)
    play = (G.BACKLASH + alt_layouts.RING_BACKLASH) / (2 * math.tan(G.PANG))
    say("ring can drop %.2f mm onto its pads; the meshes allow %.2f mm"
        % (PAD_GAP, play), play - PAD_GAP >= 0.2)
    pad_in = r_out + PAD_GAP
    block_in = pad_in + RIB_PROUD
    pads, ribs = [], []
    for k in range(PAD_N):
        deg = PAD_A0 + 360.0 * k / PAD_N
        a = math.radians(deg)
        ux, uy, tx, ty = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
        rib = Polygon([(r * ux + w * tx, r * uy + w * ty)
                       for r, w in ((pad_in, -RIB_W / 2), (pad_in, RIB_W / 2),
                                    (block_in + 0.3, RIB_W / 2),
                                    (block_in + 0.3, -RIB_W / 2))])
        pad = unary_union([sector(block_in, G.RIM_IN_R + 0.5, deg,
                                  PAD_HALF_DEG), rib])
        if pad.geom_type != "Polygon":
            raise RuntimeError("guide block and rib did not join")
        pads.append(Polygon(pad.exterior))
        ribs.append(rib)
    crest = RING_RAIL[1] - RING_RAIL[0] - 2 * RAIL_CHAMFER
    say("ridge under the ring: %.1f mm wide at its base, %.1f mm crest; "
        "each rib %.1f mm wide, %.2f mm proud of its block"
        % (RING_RAIL[1] - RING_RAIL[0], crest, RIB_W, RIB_PROUD),
        0.4 <= crest <= 0.8)
    keepers = [sector(KEEPER_IN_R, G.RIM_IN_R - 0.4,
                      PAD_A0 + 360.0 * k / PAD_N, PAD_HALF_DEG)
               for k in range(PAD_N)]
    pad_screws = [G.pol(PAD_SCREW_R, PAD_A0 + 360.0 * k / PAD_N)
                  for k in range(PAD_N)]
    say("keepers overlap the ring by %.1f mm and stop %.2f mm short of its "
        "teeth" % (r_out - KEEPER_IN_R, KEEPER_IN_R - root),
        r_out - KEEPER_IN_R >= 2.5 and KEEPER_IN_R - root >= 1.0)
    wall_in = PAD_SCREW_R - G.PILOT_R - block_in
    wall_out = G.PLATE_R - PAD_SCREW_R - G.PILOT_R
    say("pad screw has %.2f mm of plastic inside it and %.2f outside"
        % (wall_in, wall_out), wall_in >= 1.2 and wall_out >= 1.2)

    # ---- rear housing --------------------------------------------------
    x0, y0, x1, y1 = BAY
    hous = unary_union([Point(0, 0).buffer(CAN_R),
                        Point(motor["a"]).buffer(POD_R),
                        Point(motor["b"]).buffer(POD_R), box(*BAY)])
    hous = hous.buffer(6.0).buffer(-6.0)
    if hous.geom_type != "Polygon":
        raise RuntimeError("rear housing is not one piece")
    hous = Polygon(hous.exterior).simplify(0.05)
    inner = hous.buffer(-HOUSING_WALL).simplify(0.05)
    if inner.geom_type != "Polygon":
        raise RuntimeError("rear housing interior is split")
    say("rear housing stays 2 mm inside the plate edge",
        Point(0, 0).buffer(G.PLATE_R - 2.0, quad_segs=64).contains(hous))
    n_out, n_in = len(hous.exterior.coords) - 1, len(inner.exterior.coords) - 1
    say("housing wall sketch has %d line segments (limit 300)"
        % (n_out + n_in), n_out + n_in <= 300)

    def screw_room(p):
        """Room round a counterbored housing screw, seen from the front."""
        room = min(G.dist(p, c) - G.CBORE_R - r for c, r in bosses)
        room = min(room, RING_RAIL[0] - G.dist((0, 0), p) - G.CBORE_R)
        return room

    can_rot = max(range(0, 120, 5), key=lambda a: min(
        screw_room(G.pol(39.5, a + 120.0 * i)) for i in range(3)))
    can_screws = [G.pol(39.5, can_rot + 120.0 * i) for i in range(3)]

    def pod_at(a):
        return [(motor["b"][0] + s * POD_SCREW_OFF * math.cos(a),
                 motor["b"][1] + s * POD_SCREW_OFF * math.sin(a))
                for s in (1, -1)]

    pod_ang = max((math.radians(a) for a in range(0, 180, 5)),
                  key=lambda a: min(screw_room(p) for p in pod_at(a)))
    pod_screws = pod_at(pod_ang)
    screws = can_screws + pod_screws + BAY_SCREWS
    tight = min(screw_room(p) for p in screws)
    say("%d housing screws clear every boss and the ring rail by %.1f mm"
        % (len(screws), tight), tight >= 1.0)
    say("every housing screw pillar is inside the housing",
        all(hous.buffer(-PILLAR_R).contains(Point(p)) for p in screws))

    # motor seats: a square block round each motor, B's turned with its pod
    def seat(c, ang):
        h = SOCKET_HALF
        pts = [(-h, -h), (h, -h), (h, h), (-h, h)]
        ca, sa = math.cos(ang), math.sin(ang)
        return Polygon([(c[0] + x * ca - y * sa, c[1] + x * sa + y * ca)
                        for x, y in pts])

    seats = {"a": seat(motor["a"], 0.0), "b": seat(motor["b"], pod_ang)}
    say("both motor seats are inside the housing walls",
        all(inner.contains(s) for s in seats.values()))
    pillars = [Point(p).buffer(PILLAR_R) for p in screws]
    tight = min(seats["a"].distance(p) for p in pillars[:3])
    say("motor A's seat clears the can screw pillars by %.1f mm" % tight,
        tight >= 0.5)

    # controls on the bay's underside, either side of motor B's pod
    spans = ((x0 + HOUSING_WALL, motor["b"][0] - POD_R - 2.0),
             (motor["b"][0] + POD_R + 2.0, x1 - HOUSING_WALL))
    face = {nm: box(x - hx, z - hz, x + hx, z + hz)
            for nm, (x, z, hx, hz, _up) in CONTROLS.items()}
    fits = all(any(box(lo, HOUSING_WALL, hi, HOUSING_DEPTH - HOUSING_WALL)
                   .contains(f) for lo, hi in spans) for f in face.values())
    names = list(face)
    tight = min(face[a].distance(face[b]) for i, a in enumerate(names)
                for b in names[i + 1:])
    say("control bay: 5 parts fit beside motor B's pod, closest pair "
        "%.1f mm apart" % tight, fits and tight >= 2.0)
    bodies = {nm: box(x - hx, y0 + HOUSING_WALL, x + hx,
                      y0 + HOUSING_WALL + up)
              for nm, (x, _z, hx, _hz, up) in CONTROLS.items()}
    tight = min(b.distance(o) for b in bodies.values()
                for o in pillars + list(seats.values()))
    say("control parts clear the screw pillars and motor seats by %.1f mm"
        % tight, tight >= 1.0)
    uy, uz, uhy, uhz, ureach = USB_SIDE
    side = box(x1 - HOUSING_WALL - ureach, uy - uhy,
               x1 - HOUSING_WALL, uy + uhy)
    tight = min(side.distance(o) for o in
                pillars + list(seats.values()) + list(bodies.values()))
    on_wall = (y0 + HOUSING_WALL + 1.0 <= uy - uhy
               and uy + uhy <= y1 - HOUSING_WALL - 1.0
               and HOUSING_WALL <= uz - uhz
               and uz + uhz <= HOUSING_DEPTH - HOUSING_WALL)
    hidden = G.PLATE_R - G.dist((0, 0), (x1 + USB_PLUG_LEN, uy))
    say("side-wall USB-C position clears everything in the bay by %.1f mm "
        "and its plug ends %.1f mm inside the plate edge" % (tight, hidden),
        on_wall and tight >= 1.5 and hidden >= 2.0)
    free = inner.difference(unary_union(pillars + list(seats.values())))
    # shrink the free floor by 1.5 mm: what is left is where a 3 mm wire
    # lane can run. Its biggest piece must hold the bay and touch both seats.
    lane = free.buffer(-1.5)
    main = max(getattr(lane, "geoms", [lane]), key=lambda q: q.area)
    reach = max(main.distance(q) for q in seats.values())
    say("a 3 mm wire lane joins both motor seats to the control bay",
        main.contains(Point(x1 - 12.0, (y0 + y1) / 2.0)) and reach <= 1.6)

    # ---- decoration stays inside its own gear ----------------------------
    bad = []
    for x in list(g.values()) + [halo_variant(d, k) for k in HALO_OPTIONS]:
        if x["kind"] == "ring":
            continue
        wins, hls = d.decoration(x)
        shapes = [Polygon(w) for w in wins] \
            + [Point(a, b).buffer(r) for a, b, r in hls]
        keep = G.disc(x["spec"]["root"] - 1.8)
        hub = x["deco"].get("bore", G.BORE_R) + 2.0
        for i, s in enumerate(shapes):
            if not keep.contains(s) or s.distance(Point(0, 0)) < hub \
                    or any(s.distance(t) < 1.6 for t in shapes[i + 1:]):
                bad.append(x["name"])
    say("windows and holes leave a rim, a hub and 1.6 mm spokes in every "
        "gear%s" % ("" if not bad else ": NOT in %s" % sorted(set(bad))),
        not bad)

    # ---- parts and screws -------------------------------------------------
    gears = [n for n, x in g.items() if not x["pinion"]]
    n_caps = sum(len(c) for c in caps)
    parts = dict(plate=1, gears=len(gears), keys=2, bars=2, keepers=PAD_N,
                 caps=n_caps, housing=1, cradles=2)
    n_screws = n_caps + len(bar_screws) + PAD_N + len(screws)
    say("%d printed parts, %d M3 screws" % (sum(parts.values()), n_screws))
    for t in "ab":
        d.fixed.pop()                      # the engine's concept bars
    bar_polys = {}
    for t, mid in (("a", "a_drive"), ("b", "b_drive")):
        e0, e1 = [g[p]["c"] if isinstance(p, str) else p
                  for p in BAR_POSTS[t]]
        pts = [e0, g[mid]["c"], e1]
        bar_polys[t] = unary_union(
            [G.capsule(p, q, 9.0) for p, q in zip(pts, pts[1:])]
            + [Point(p).buffer(6.0) for p in pts]).simplify(0.05)
    d.fixed += [bar_polys["a"], bar_polys["b"]] + keepers

    # ---- the two bearing options, checked the same way -------------------
    m = MR63
    mr_r = m["ring_out"] + m["od"] / 2.0 + m["gap"]
    mr_reach = mr_r + m["od"] / 2.0
    say("MR63 option: ring band %.2f mm, rollers stop %.2f mm short of the "
        "rim, ring edge %.2f mm outside the rail, running gap %.2f of the "
        "%.2f mm the meshes allow"
        % (m["ring_out"] - root, G.RIM_IN_R - mr_reach,
           m["ring_out"] - RING_RAIL[1], m["gap"], play),
        m["ring_out"] - root >= 5.0 and G.RIM_IN_R - mr_reach >= 0.5
        and m["ring_out"] - RING_RAIL[1] >= 1.0 and play - m["gap"] >= 0.2
        and m["ring_out"] - KEEPER_IN_R >= 2.5)
    mr_cs = [G.pol(mr_r, PAD_A0 + 360.0 * k / PAD_N) for k in range(PAD_N)]
    b = B608
    b_r = b["track_r"] - b["od"] / 2.0 - b["gap"]
    b_cs = [G.pol(b_r, a) for a in b["angles"]]
    post_gap = min(d.gap(("post", c, 0.0, b["post_r"], ()), r)
                   for c in b_cs for r in rot if 1 in r[4])
    # the bearings sit in front of layer 1: they must miss everything that
    # stands up through that space
    upright = [(g[n]["c"], G.CAP_R) for n in plain] \
        + [(c, G.CAP_R) for c in STANDOFFS] \
        + [(x["c"], x["spec"]["tip"]) for x in g.values()
           if x["axis"] == "rigid" and min(x["layers"]) == 2] \
        + [(g["a_slow"]["c"], g["a_slow"]["spec"]["tip"])]
    body_gap = min(G.dist(c, o) - r - b["od"] / 2.0
                   for c in b_cs for o, r in upright)
    body_gap = min([body_gap] + [p.distance(Point(c)) - b["od"] / 2.0
                                 for c in b_cs for p in bar_polys.values()])
    say("608 option: track %.2f mm outside the tooth roots, posts clear the "
        "back-layer gears by %.1f mm, bearings clear caps, bars and pinions "
        "by %.1f mm and stop %.2f mm inside the keepers"
        % (b["track_r"] - root, post_gap, body_gap,
           KEEPER_IN_R - (b_r + b["od"] / 2.0)),
        b["track_r"] >= root and post_gap >= G.GAP_MIN and body_gap >= 1.0
        and KEEPER_IN_R - (b_r + b["od"] / 2.0) >= 1.0)
    supports = dict(mr63=dict(m, r=mr_r, centres=mr_cs),
                    b608=dict(b, r=b_r, centres=b_cs,
                              collar=b["width"] + FLOAT_G))
    print("== astrolabe: structure")
    print("\n".join(lines))

    s = dict(
        z=dict(PLATE_T=PLATE_T, RAIL_H=RAIL_H, GEAR_T=GEAR_T, GAP1=GAP1,
               GEAR2_T=GEAR2_T, GAP2=GAP2, GEAR3_T=GEAR3_T, FLOAT_G=FLOAT_G,
               CAP_T=CAP_T, BAR_T=BAR_T, RIM_H=RIM_H),
        plain=plain, tall2=tall2, tall3=tall3, caps=caps, anchors=anchors,
        motor=motor, centre=centre, bars=bar_polys, bar_screws=bar_screws,
        pads=pads, ribs=ribs, keepers=keepers, pad_screws=pad_screws,
        supports=supports,
        housing=hous, housing_inner=inner, can_screws=can_screws,
        pod_screws=pod_screws, pod_deg=math.degrees(pod_ang),
        screws=screws, seats=seats, parts=parts, n_screws=n_screws,
        depth=PLATE_T + RIM_H + HOUSING_DEPTH,
    )
    return d, s, ok


def write_data(d, s):
    """Constants for the Fusion part script, all lengths in mm."""
    g = d.g

    def rnd(o):
        if isinstance(o, float):
            return round(o, 4)
        if isinstance(o, (list, tuple)):
            return type(o)(rnd(v) for v in o)
        if isinstance(o, dict):
            return {k: rnd(v) for k, v in o.items()}
        return o

    def ring_pts(poly):
        return [tuple(p) for p in list(poly.exterior.coords)[:-1]]

    gears = {}
    for n, x in g.items():
        if x["kind"] == "ring":
            si = x["spec_int"]
            gears[n] = dict(N_int=si["N"], tip_int=si["tip"],
                            root_int=si["root"], r_out=x["r_out"],
                            c=x["c"], layers=x["layers"], train=x["train"],
                            speed=x["speed"],
                            space_int=G.space(si, x["phase_int"]))
            continue
        wins, hls = d.decoration(x)
        sp = x["spec"]
        gears[n] = dict(N=sp["N"], tip=sp["tip"], root=sp["root"], c=x["c"],
                        layers=x["layers"], train=x["train"],
                        speed=x["speed"], axis=x["axis"],
                        bore=x["deco"].get("bore", G.BORE_R),
                        space=G.space(sp, x["phase"]),
                        windows=[list(w) for w in wins], holes=list(hls))
    data = dict(
        MOD=G.MOD, PANG_DEG=math.degrees(G.PANG), BACKLASH=G.BACKLASH,
        RING_BACKLASH=alt_layouts.RING_BACKLASH,
        PLATE_R=G.PLATE_R, RIM_IN_R=G.RIM_IN_R, POST_R=G.POST_R,
        BORE_R=G.BORE_R, SHOULDER_R=G.SHOULDER_R, BOSS_R=G.BOSS_R,
        CAP_R=G.CAP_R, PILOT_R=G.PILOT_R, SCREW_R=G.SCREW_R,
        CBORE_R=G.CBORE_R, COLLAR_R=G.COLLAR_R,
        DRIVE_BOSS_R=G.DRIVE_BOSS_R, STACK=s["z"],
        KEY_HEX=G.hexagon(G.KEY_AF),
        KEY_HOLE=G.hexagon(G.KEY_AF + 2 * G.KEY_GAP), KEY_BORE=G.d_bore(),
        POSTS_L1=[g[n]["c"] for n in s["plain"]],
        POSTS_L2=[g[n]["c"] for n in s["tall2"]],
        POSTS_L3=[g[n]["c"] for n in s["tall3"]],
        CENTRE_POST=s["centre"],
        STANDOFFS=STANDOFFS,
        CAPS_L1=s["caps"][0], CAPS_L2=s["caps"][1], CAPS_L3=s["caps"][2],
        MOTORS=s["motor"],
        BARS={t: ring_pts(p) for t, p in s["bars"].items()},
        BAR_SCREWS=s["bar_screws"],
        RING_RAIL=RING_RAIL, RAIL_CHAMFER=RAIL_CHAMFER, PAD_GAP=PAD_GAP,
        PADS=[ring_pts(p) for p in s["pads"]],
        KEEPERS=[ring_pts(p) for p in s["keepers"]],
        PAD_SCREWS=s["pad_screws"],
        HOUSING=dict(outline=ring_pts(s["housing"]),
                     inner=ring_pts(s["housing_inner"]), bay=BAY,
                     depth=HOUSING_DEPTH, wall=HOUSING_WALL,
                     can_screws=s["can_screws"], pod_screws=s["pod_screws"],
                     bay_screws=BAY_SCREWS, pod_deg=s["pod_deg"],
                     socket_half=SOCKET_HALF, pillar_r=PILLAR_R,
                     controls=CONTROLS, control_holes=CONTROL_HOLES,
                     usb_side=USB_SIDE,
                     keyhole=(0.0, 24.0, 33.0)),
        GEARS=gears,
    )
    out = ['# GENERATED by gen_astrolabe.py - do not edit. All lengths mm.']
    for k, v in data.items():
        out.append("%s = %s" % (k, pprint.pformat(rnd(v), width=78,
                                                  compact=True)))
    (HERE / "astrolabe_data.py").write_text("\n".join(out) + "\n",
                                            encoding="utf-8", newline="\n")


def main():
    d, s, ok = build()
    if ok:
        write_data(d, s)
        d.preview(HERE / "astrolabe.png", labels=False)
        print("  wrote astrolabe_data.py and astrolabe.png")
    print("ASTROLABE %s" % ("OK" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
