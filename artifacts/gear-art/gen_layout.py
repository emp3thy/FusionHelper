"""Offline layout generator and checker for the 250 mm gear-art piece.

Pure geometry, millimetres. Decides tooth counts, centres and mesh phases,
generates the nautilus pair, proves every mesh and clearance numerically
with shapely, then writes:

  gearart_data.py   constants the Fusion part script is concatenated with
  preview.png       front view at the assembled pose
  preview.gif       the train turning (sun = one turn per loop segment)

Run:  python artifacts/gear-art/gen_layout.py
Nothing here touches Fusion.
"""
import math
import pprint
import sys
from pathlib import Path

from shapely import affinity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

HERE = Path(__file__).parent

# ---- fixed design constants (mm) --------------------------------------
MOD = 1.5                    # module, every gear
PANG = math.radians(25.0)    # pressure angle (12T pinion needs > 20 deg)
BACKLASH = 0.15              # tooth thinning per gear at the pitch line
ADD, DED = 1.0 * MOD, 1.25 * MOD
FIELD_R = 120.0              # nothing rotating may pass this radius
RIM_IN_R, PLATE_R = 122.0, 125.0
POST_R = 3.5                 # journal post radius (gear bore = +0.2)
BORE_R = 3.7
SHOULDER_R = 5.0             # tall idler post below its gear
BOSS_R = 5.5                 # thrust boss under every posted gear
CAP_R = 6.0
PILOT_R = 1.35               # M3 self-tapping pilot
SCREW_R = 1.7                # M3 clearance
HEX_AF = 12.0                # nautilus drive hex (on gear C's hub)
HEX_GAP = 0.15
COLLAR_R = 8.0               # round spacer below the hex
KEY_AF = 7.8                 # motor drive key (hex with a D bore)
KEY_GAP = 0.2
GAP_MIN = 1.2                # min clearance between non-meshing rotors
N_PLANETS = 3
# second drive: motor B sits behind nautilus 2 and turns it directly
DRIVE_SHAFT_R = 5.0          # printed drive shaft journal
DRIVE_BORE_R = 5.2           # bushing tube bore
DRIVE_TUBE_R = 7.0           # bushing tube outside
CAN_R, POD_R = 45.0, 21.0    # rear motor can (A) and motor pod (B)
POD_SCREW_OFF = 15.0         # pod screws either side of the shaft
CBORE_R = 3.1

SUN_N, PLANET_N, RING_INT_N, RING_EXT_N = 18, 21, 60, 72
# satellites on the ring's outer teeth: name -> (teeth, angle deg)
SATS = {"gear_a": (39, 130.0), "gear_h": (20, 92.0), "gear_b": (19, 62.0),
        "gear_d": (30, 5.0), "gear_g": (32, 290.0), "gear_c": (24, 250.0),
        "gear_f": (34, 178.0)}
B2_N, B2_R = 29, 88.0        # second gear on B's branch, at this radius
PINION_N, SLOW_N, SLOW_R = 12, 48, 78.0   # reduction on D's branch
NAUT_N, NAUT_RATIO, NAUT2_R = 35, 2.0, 72.0


def rp(n):
    return MOD * n / 2.0


def inv(a):
    return math.tan(a) - a


def gspec(n, internal=False):
    r = rp(n)
    if internal:
        return dict(N=n, rp=r, tip=r - ADD, root=r + DED, internal=True)
    return dict(N=n, rp=r, tip=r + ADD, root=r - DED, internal=False)


def psi(g, r):
    """Half angular thickness of a tooth at radius r (orrery recipe)."""
    rb = g["rp"] * math.cos(PANG)
    ap = math.acos(min(1.0, rb / g["rp"]))
    ar = math.acos(min(1.0, rb / max(r, rb)))
    p = math.pi / (2 * g["N"]) - BACKLASH / (2 * g["rp"])
    if g["internal"]:
        return p - inv(ap) + inv(ar)
    return p + inv(ap) - inv(ar)


def space(g, phase=0.0, n_flank=5):
    """One tooth-space polygon centred on angle `phase` (print-proven
    orrery recipe: external spaces close OUTSIDE the tip circle)."""
    half = math.pi / g["N"]
    lo, hi = ((g["tip"], g["root"]) if g["internal"]
              else (g["root"], g["tip"]))
    rs = [lo + (hi - lo) * i / (n_flank - 1.0) for i in range(n_flank)]
    pts = []
    for r in rs:
        a = phase + half - psi(g, r)
        pts.append((r * math.cos(a), r * math.sin(a)))
    if not g["internal"]:
        ov = g["tip"] + 0.8
        a1 = phase + half - psi(g, g["tip"])
        a2 = phase - (half - psi(g, g["tip"]))
        pts.append((ov * math.cos(a1), ov * math.sin(a1)))
        pts.append((ov * math.cos(a2), ov * math.sin(a2)))
    for r in reversed(rs):
        a = phase - (half - psi(g, r))
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def disc(r, n=180):
    return Point(0, 0).buffer(r, quad_segs=n // 4)


def gear_poly(g, phase):
    """2D outline at the origin with a space centred on `phase`."""
    if g["internal"]:
        raise ValueError("use ring_poly")
    body = disc(g["tip"])
    cuts = [Polygon(space(g, phase + 2 * math.pi * k / g["N"]))
            for k in range(g["N"])]
    return body.difference(unary_union(cuts))


def ring_poly(gi, pi, ge, pe):
    body = disc(ge["tip"]).difference(disc(gi["tip"]))
    cuts = [Polygon(space(gi, pi + 2 * math.pi * k / gi["N"]))
            for k in range(gi["N"])]
    cuts += [Polygon(space(ge, pe + 2 * math.pi * k / ge["N"]))
             for k in range(ge["N"])]
    return body.difference(unary_union(cuts))


def wrap(a, period):
    return a % period


def phase_ext(n1, ph1, n2, theta12):
    """Space phase of gear 2 so it meshes gear 1 (both external); theta12
    is the direction from gear 1 to gear 2."""
    ph2 = theta12 + math.pi - (n1 / float(n2)) * (ph1 - theta12) \
        + math.pi / n2
    return wrap(ph2, 2 * math.pi / n2)


def phase_int(n1, ph1, n_ring, theta):
    """Space phase of an internal ring meshing external gear 1 that sits
    at direction theta from the ring centre."""
    ph = theta + (ph1 + math.pi / n1 - theta) * n1 / float(n_ring)
    return wrap(ph, 2 * math.pi / n_ring)


def pol(r, deg):
    a = math.radians(deg)
    return (r * math.cos(a), r * math.sin(a))


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def circle_x(c1, r1, c2, r2, pick):
    """Intersection of two circles; pick=+1/-1 chooses the side."""
    d = dist(c1, c2)
    if d > r1 + r2 or d < abs(r1 - r2):
        raise ValueError("circles do not intersect")
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, r1 * r1 - a * a))
    ux, uy = (c2[0] - c1[0]) / d, (c2[1] - c1[1]) / d
    return (c1[0] + a * ux - pick * h * uy, c1[1] + a * uy + pick * h * ux)


def mesh_report(name, g1, g2, cd, internal=False):
    """Line-of-action tip interference margins and contact ratio."""
    sa = math.sin(PANG)
    rb1 = g1["rp"] * math.cos(PANG)
    rb2 = g2["rp"] * math.cos(PANG)
    pb = math.pi * MOD * math.cos(PANG)
    if not internal:
        m1 = cd * sa - math.sqrt(g1["tip"] ** 2 - rb1 ** 2)
        m2 = cd * sa - math.sqrt(g2["tip"] ** 2 - rb2 ** 2)
        cr = (math.sqrt(g1["tip"] ** 2 - rb1 ** 2)
              + math.sqrt(g2["tip"] ** 2 - rb2 ** 2) - cd * sa) / pb
    else:   # g1 pinion inside g2 ring
        m1 = g2["tip"] - math.sqrt(rb2 ** 2 + (cd * sa) ** 2)
        m2 = m1
        cr = (math.sqrt(g1["tip"] ** 2 - rb1 ** 2)
              - math.sqrt(max(0.0, g2["tip"] ** 2 - rb2 ** 2))
              + cd * sa) / pb
    ok = m1 > 0.05 and m2 > 0.05 and cr > 1.15
    print("  mesh %-18s LOA margins %.2f %.2f mm  contact ratio %.2f  %s"
          % (name, m1, m2, cr, "ok" if ok else "FAIL"))
    return ok


def tip_land(g):
    return 2 * g["tip"] * psi(g, g["tip"])


# ---- nautilus pair -----------------------------------------------------
class Nautilus:
    """Two identical log-spiral gears, r = a*exp(k*theta), one turn.
    Teeth sit a quarter pitch off the step so one shape meshes itself."""

    def __init__(self, n, ratio):
        self.n = n
        self.k = math.log(ratio) / (2 * math.pi)
        self.q = math.sqrt(1 + self.k ** 2)
        self.pitch = math.pi * MOD
        self.length = n * self.pitch
        self.a = self.length * self.k / (self.q * (ratio - 1.0))
        self.big = self.a * ratio
        self.cd = self.a + self.big

    def theta_at(self, s):
        return math.log(1 + s * self.k / (self.a * self.q)) / self.k

    def frame(self, th):
        r = self.a * math.exp(self.k * th)
        c, s = math.cos(th), math.sin(th)
        p = (r * c, r * s)
        nrm = ((c + self.k * s) / self.q, (s - self.k * c) / self.q)
        return r, p, nrm

    def body(self, n=240):
        pts = []
        for i in range(n + 1):
            th = 2 * math.pi * i / n
            _, p, nrm = self.frame(th)
            pts.append((p[0] - DED * nrm[0], p[1] - DED * nrm[1]))
        return Polygon(pts)

    def tooth(self, i, n_flank=4):
        s = (i + 0.25) * self.pitch
        th = self.theta_at(s)
        r, p, nrm = self.frame(th)
        rho = r * self.q                       # radius of curvature
        oc = (p[0] - rho * nrm[0], p[1] - rho * nrm[1])
        base = math.atan2(nrm[1], nrm[0])
        rb = rho * math.cos(PANG)
        half_p = (self.pitch / 4.0 - BACKLASH / 2.0) / rho
        lo, hi = rho - DED - 0.4, rho + ADD
        rs = [lo + (hi - lo) * j / (n_flank - 1.0) for j in range(n_flank)]

        def half(rr):
            ar = math.acos(min(1.0, rb / max(rr, rb)))
            return half_p + inv(PANG) - inv(ar)

        left = [(oc[0] + rr * math.cos(base + half(rr)),
                 oc[1] + rr * math.sin(base + half(rr))) for rr in rs]
        right = [(oc[0] + rr * math.cos(base - half(rr)),
                  oc[1] + rr * math.sin(base - half(rr))) for rr in rs]
        return Polygon(left + right[::-1])

    def outline(self):
        shape = unary_union([self.body()]
                            + [self.tooth(i) for i in range(self.n)])
        if shape.geom_type != "Polygon":
            raise RuntimeError("nautilus outline is not one polygon")
        return Polygon(shape.exterior)

    def mate_theta(self, th1):
        """Body angle of gear 2 facing gear 1's body angle th1."""
        r2 = self.cd - self.a * math.exp(self.k * th1)
        return math.log(r2 / self.a) / self.k

    def pose(self, shape, c1, c2, th1):
        """Both gears placed at c1, c2 with gear 1's body angle th1 on
        the line of centres. Returns (poly1, poly2, rot1, rot2) rad."""
        lam = math.atan2(c2[1] - c1[1], c2[0] - c1[0])
        rot1 = lam - th1
        rot2 = lam + math.pi - self.mate_theta(th1)
        p1 = affinity.translate(
            affinity.rotate(shape, rot1, origin=(0, 0), use_radians=True),
            c1[0], c1[1])
        p2 = affinity.translate(
            affinity.rotate(shape, rot2, origin=(0, 0), use_radians=True),
            c2[0], c2[1])
        return p1, p2, rot1, rot2


def relieve_nautilus(nt, shape, steps=720):
    """Roll the pair through one cycle. Returns (max interference area,
    shape2) where shape2 is `shape` with everything gear 1 sweeps through
    removed (plus a 0.08 mm skin), so the pair cannot bind anywhere,
    including through the step."""
    c1, c2 = (0.0, 0.0), (nt.cd, 0.0)
    worst = 0.0
    swept = []
    for i in range(steps):
        th1 = 2 * math.pi * (i + 0.5) / steps
        p1, p2, _r1, r2 = nt.pose(shape, c1, c2, th1)
        worst = max(worst, p1.intersection(p2).area)
        # gear 1 expressed in gear 2's body frame
        g = affinity.translate(p1, -c2[0], -c2[1])
        g = affinity.rotate(g, -r2, origin=(0, 0), use_radians=True)
        swept.append(g.buffer(0.08))
        if len(swept) >= 60:
            swept = [unary_union(swept)]
    cut = shape.difference(unary_union(swept))
    if cut.geom_type != "Polygon":
        cut = max(cut.geoms, key=lambda q: q.area)
    cut = Polygon(cut.exterior).simplify(0.02)
    return worst, cut


def nautilus_check(nt, s1, s2, steps=720):
    c1, c2 = (0.0, 0.0), (nt.cd, 0.0)
    worst = 0.0
    for i in range(steps):
        th1 = 2 * math.pi * (i + 0.25) / steps
        lam = 0.0
        rot1 = lam - th1
        rot2 = lam + math.pi - nt.mate_theta(th1)
        p1 = affinity.rotate(s1, rot1, origin=(0, 0), use_radians=True)
        p2 = affinity.translate(
            affinity.rotate(s2, rot2, origin=(0, 0), use_radians=True),
            c2[0], c2[1])
        worst = max(worst, p1.intersection(p2).area)
    return worst


# ---- decoration: spoke windows and holes (gear-local coordinates) ------
def windows(n, r_in, r_out, spoke_w, twist_deg=0.0):
    """n annular-sector windows separated by spokes of width spoke_w."""
    out = []
    for k in range(n):
        mid = 2 * math.pi * k / n + math.radians(twist_deg)
        span = 2 * math.pi / n
        pts = []
        for r, order in ((r_out, 1), (r_in, -1)):
            half = span / 2.0 - math.asin(min(0.99, spoke_w / (2.0 * r)))
            steps = max(3, int(round(half * r / 2.2)))
            arc = [mid + half * (2.0 * j / steps - 1.0)
                   for j in range(steps + 1)]
            if order < 0:
                arc = arc[::-1]
            pts += [(r * math.cos(a), r * math.sin(a)) for a in arc]
        out.append(pts)
    return out


def holes(n, r_mid, r_hole, twist_deg=0.0):
    return [(r_mid * math.cos(2 * math.pi * k / n + math.radians(twist_deg)),
             r_mid * math.sin(2 * math.pi * k / n + math.radians(twist_deg)),
             r_hole) for k in range(n)]


def hexagon(af, rot=0.0):
    rc = af / math.sqrt(3.0)
    return [(rc * math.cos(rot + math.pi / 3 * i),
             rc * math.sin(rot + math.pi / 3 * i)) for i in range(6)]


def d_bore(d=3.1, flat=2.6, n=20):
    """3 mm D-shaft socket: a circle with one chord, as a polygon."""
    r = d / 2.0
    off = flat - r                      # chord distance from centre
    a0 = math.acos(off / r)
    pts = []
    for i in range(n + 1):
        a = a0 + (2 * math.pi - 2 * a0) * i / n
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def capsule(p, q, w, n=6):
    ang = math.atan2(q[1] - p[1], q[0] - p[0])
    pts = []
    for c, a0 in ((q, ang - math.pi / 2), (p, ang + math.pi / 2)):
        for i in range(n + 1):
            a = a0 + math.pi * i / n
            pts.append((c[0] + w / 2 * math.cos(a),
                        c[1] + w / 2 * math.sin(a)))
    return Polygon(pts)


def main():
    ok = True
    gears = {}        # name -> dict for the data file
    polys = {}        # name -> shapely polygon at the assembled pose
    speed = {}        # name -> turns per sun turn (signed)

    def place(poly, c):
        return affinity.translate(poly, c[0], c[1])

    # ---- planetary core (fixed planet posts, ring is the output) ------
    sun, planet = gspec(SUN_N), gspec(PLANET_N)
    r_int, r_ext = gspec(RING_INT_N, internal=True), gspec(RING_EXT_N)
    if RING_INT_N != SUN_N + 2 * PLANET_N:
        raise RuntimeError("ring != sun + 2*planet")
    if (SUN_N + RING_INT_N) % N_PLANETS:
        raise RuntimeError("planets cannot be equally spaced")
    st = sun["rp"] + planet["rp"]
    print("planetary: sun %dT planets %dT ring %dT/%dT, station %.2f mm"
          % (SUN_N, PLANET_N, RING_INT_N, RING_EXT_N, st))
    ok &= mesh_report("sun-planet", sun, planet, st)
    ok &= mesh_report("planet-ring", planet, r_int, st, internal=True)

    sun_ph = 0.0
    gears["sun"] = dict(spec=sun, phase=sun_ph, c=(0.0, 0.0), layer=1)
    polys["sun"] = gear_poly(sun, sun_ph)
    speed["sun"] = 1.0
    ring_phs = []
    planet_cs = []
    for i in range(N_PLANETS):
        ang = math.radians(90.0 + 360.0 * i / N_PLANETS)
        c = (st * math.cos(ang), st * math.sin(ang))
        ph = phase_ext(SUN_N, sun_ph, PLANET_N, ang)
        nm = "planet_%d" % (i + 1)
        gears[nm] = dict(spec=planet, phase=ph, c=c, layer=1)
        polys[nm] = place(gear_poly(planet, ph), c)
        speed[nm] = -SUN_N / float(PLANET_N)
        ring_phs.append(phase_int(PLANET_N, ph, RING_INT_N, ang))
        planet_cs.append(c)
    per = 2 * math.pi / RING_INT_N
    spread = max(min(abs(p - ring_phs[0]), per - abs(p - ring_phs[0]))
                 for p in ring_phs)
    if spread > 1e-9:
        raise RuntimeError("planet stations disagree on ring phase")
    ring_ext_ph = 0.0
    gears["ring"] = dict(spec=r_ext, spec_int=r_int, phase=ring_ext_ph,
                         phase_int=ring_phs[0], c=(0.0, 0.0), layer=1)
    polys["ring"] = ring_poly(r_int, ring_phs[0], r_ext, ring_ext_ph)
    speed["ring"] = -SUN_N / float(RING_INT_N) * -1.0 * -1.0
    # sun + -> planets - -> internal ring keeps the planets' sense
    speed["ring"] = speed["planet_1"] * PLANET_N / float(RING_INT_N)

    # ---- satellites on the ring's outer teeth -------------------------
    for nm, (n, deg) in SATS.items():
        g = gspec(n)
        cd = r_ext["rp"] + g["rp"]
        ang = math.radians(deg)
        c = (cd * math.cos(ang), cd * math.sin(ang))
        ph = phase_ext(RING_EXT_N, ring_ext_ph, n, ang)
        gears[nm] = dict(spec=g, phase=ph, c=c, layer=1)
        polys[nm] = place(gear_poly(g, ph), c)
        speed[nm] = -speed["ring"] * RING_EXT_N / float(n)
        ok &= mesh_report("ring-" + nm, r_ext, g, cd)

    # B's second gear
    gb, g2 = gears["gear_b"], gspec(B2_N)
    cd = gb["spec"]["rp"] + g2["rp"]
    c = circle_x((0, 0), B2_R, gb["c"], cd, -1)
    ang = math.atan2(c[1] - gb["c"][1], c[0] - gb["c"][0])
    ph = phase_ext(gb["spec"]["N"], gb["phase"], B2_N, ang)
    gears["gear_b2"] = dict(spec=g2, phase=ph, c=c, layer=1)
    polys["gear_b2"] = place(gear_poly(g2, ph), c)
    speed["gear_b2"] = -speed["gear_b"] * gb["spec"]["N"] / float(B2_N)
    ok &= mesh_report("b-b2", gb["spec"], g2, cd)

    # D carries a tall 12T pinion that drives the slow wheel on layer 2
    gd, gp, gs = gears["gear_d"], gspec(PINION_N), gspec(SLOW_N)
    pin_ph = 0.0
    gears["pinion"] = dict(spec=gp, phase=pin_ph, c=gd["c"], layer=2)
    polys["pinion"] = place(gear_poly(gp, pin_ph), gd["c"])
    speed["pinion"] = speed["gear_d"]
    cd = gp["rp"] + gs["rp"]
    c = circle_x((0, 0), SLOW_R, gd["c"], cd, -1)
    ang = math.atan2(c[1] - gd["c"][1], c[0] - gd["c"][0])
    ph = phase_ext(PINION_N, pin_ph, SLOW_N, ang)
    gears["slow_wheel"] = dict(spec=gs, phase=ph, c=c, layer=2)
    polys["slow_wheel"] = place(gear_poly(gs, ph), c)
    speed["slow_wheel"] = -speed["pinion"] * PINION_N / float(SLOW_N)
    ok &= mesh_report("pinion-slow", gp, gs, cd)

    # ---- nautilus pair on layer 2: its own train, on motor B ----------
    # nautilus 2 is the driver (on motor B's shaft); nautilus 1 idles on
    # gear C's post, above gear C, and shares nothing with train A.
    nt = Nautilus(NAUT_N, NAUT_RATIO)
    print("nautilus: %dT, r %.2f..%.2f mm, centre distance %.2f mm"
          % (NAUT_N, nt.a, nt.big, nt.cd))
    shape1 = nt.outline().simplify(0.02)
    raw, shape2 = relieve_nautilus(nt, shape1)
    left = nautilus_check(nt, shape1, shape2)
    print("  self-mesh interference before relief %.3f mm2, after %.4f mm2"
          " (area kept %.1f%%)" % (raw, left,
                                   100 * shape2.area / shape1.area))
    ok &= left < 0.002
    c1 = gears["gear_c"]["c"]
    c2 = circle_x((0, 0), NAUT2_R, c1, nt.cd, -1)
    th_pose = math.pi
    lam = math.atan2(c2[1] - c1[1], c2[0] - c1[0])
    rot1 = lam - th_pose
    rot2 = lam + math.pi - nt.mate_theta(th_pose)

    def naut_at(shape, rot, c):
        return place(affinity.rotate(shape, rot, origin=(0, 0),
                                     use_radians=True), c)

    polys["nautilus_1"] = naut_at(shape1, rot1, c1)
    polys["nautilus_2"] = naut_at(shape2, rot2, c2)
    naut = dict(a=nt.a, big=nt.big, cd=nt.cd, k=nt.k, c1=c1, c2=c2,
                lam=lam, th_pose=th_pose)

    # ---- clearance checks ---------------------------------------------
    print("checks:")
    meshes = [("sun", "planet_%d" % (i + 1)) for i in range(N_PLANETS)]
    meshes += [("planet_%d" % (i + 1), "ring") for i in range(N_PLANETS)]
    meshes += [("ring", nm) for nm in SATS]
    meshes += [("gear_b", "gear_b2"), ("pinion", "slow_wheel"),
               ("nautilus_1", "nautilus_2")]
    for a, b in meshes:
        ia = polys[a].intersection(polys[b]).area
        gap = polys[a].distance(polys[b])
        good = ia < 1e-6 and gap > 0.03
        ok &= good
        print("  mesh %-11s x %-11s overlap %.5f mm2  flank gap %.3f mm  %s"
              % (a, b, ia, gap, "ok" if good else "FAIL"))

    def sweep(nm):
        """(centre, swept radius) of a rotor."""
        if nm == "nautilus_1":
            return c1, nt.big + ADD
        if nm == "nautilus_2":
            return c2, nt.big + ADD
        g = gears[nm]
        return g["c"], g["spec"]["tip"]

    layer1 = [n for n in gears if gears[n]["layer"] == 1]
    layer2 = ["pinion", "slow_wheel", "nautilus_1", "nautilus_2"]
    meshed = set(meshes) | {(b, a) for a, b in meshes}
    worst = 1e9
    for group in (layer1, layer2):
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                if (a, b) in meshed or "planet" in a and b == "ring" \
                        or a == "sun" and b == "ring":
                    continue
                (ca, ra), (cb, rb_) = sweep(a), sweep(b)
                gap = dist(ca, cb) - ra - rb_
                worst = min(worst, gap)
                if gap < GAP_MIN:
                    ok = False
                    print("  CLASH %s / %s gap %.2f mm" % (a, b, gap))
    print("  tightest non-meshing rotor gap %.2f mm (min %.1f)"
          % (worst, GAP_MIN))
    far = 0.0
    for nm in list(gears) + ["nautilus_1", "nautilus_2"]:
        c, r = sweep(nm)
        far = max(far, math.hypot(*c) + r)
    print("  outermost rotor reach %.2f mm (limit %.1f)" % (far, FIELD_R))
    ok &= far <= FIELD_R

    # the slow wheel's tall post and motor B's bushing tube both pass
    # between the layer-1 gears
    tall = {"slow_wheel": (gears["slow_wheel"]["c"], SHOULDER_R),
            "drive tube B": (c2, DRIVE_TUBE_R)}
    for nm, (c, r_col) in tall.items():
        tight = 1e9
        for b in layer1:
            cb, rb_ = sweep(b)
            tight = min(tight, dist(c, cb) - rb_ - r_col)
        good = tight >= GAP_MIN
        ok &= good
        print("  %-12s column clears layer 1 by %.2f mm  %s"
              % (nm, tight, "ok" if good else "FAIL"))
    lands = [(n, tip_land(g["spec"])) for n, g in gears.items()]
    nm, land = min(lands, key=lambda t: t[1])
    print("  thinnest tooth tip: %s %.2f mm" % (nm, land))
    ok &= land > 0.45

    # ---- decoration ---------------------------------------------------
    def deco(nm, wins=(), hls=()):
        gears[nm]["windows"] = [list(w) for w in wins]
        gears[nm]["holes"] = list(hls)

    for i in range(N_PLANETS):
        deco("planet_%d" % (i + 1), hls=holes(5, 9.6, 1.9, 36))
    deco("sun")
    deco("ring")
    deco("pinion")
    deco("gear_a", wins=windows(6, 9.0, gears["gear_a"]["spec"]["root"] - 3,
                                3.2))
    deco("gear_h", hls=holes(3, 8.6, 1.8, 30))
    deco("gear_b", hls=holes(3, 7.9, 1.6, 60))
    deco("gear_b2", wins=windows(5, 8.5,
                                 gears["gear_b2"]["spec"]["root"] - 3, 3.0))
    deco("gear_c", hls=holes(4, 12.2, 1.9, 45))
    deco("gear_d", wins=windows(5, 12.2,
                                gears["gear_d"]["spec"]["root"] - 3, 3.4,
                                twist_deg=36))
    deco("gear_f", wins=windows(3, 8.5,
                                gears["gear_f"]["spec"]["root"] - 3, 4.0))
    deco("gear_g", wins=windows(4, 8.5,
                                gears["gear_g"]["spec"]["root"] - 3, 3.6,
                                twist_deg=45))
    deco("slow_wheel", wins=windows(
        6, 9.0, gears["slow_wheel"]["spec"]["root"] - 3.2, 2.8))
    # nautilus: a trail of holes growing along the spiral
    nholes = []
    step = math.radians(41.0)
    for j in range(7):
        th = math.radians(62.0) + step * j
        r_here = nt.a * math.exp(nt.k * th)
        lo, hi = 9.6, r_here - DED - 2.2
        rm = (lo + hi) / 2.0
        rh = min((hi - lo) / 2.0, rm * math.sin(step / 2.0) - 0.9)
        nholes.append((rm * math.cos(th), rm * math.sin(th), rh))
    naut["holes"] = nholes

    # every window/hole must stay inside its own gear with a 2 mm rim
    def deco_ok(nm, outline, hub_r):
        good = True
        inner = outline.buffer(-1.8)
        shapes = [Polygon(w) for w in gears.get(nm, {}).get("windows", [])]
        shapes += [Point(x, y).buffer(r) for x, y, r in
                   (gears[nm]["holes"] if nm in gears else naut["holes"])]
        for s in shapes:
            if not inner.contains(s) or s.distance(Point(0, 0)) < hub_r:
                good = False
        for i, s in enumerate(shapes):
            for t in shapes[i + 1:]:
                if s.distance(t) < 1.6:
                    good = False
        return good

    for nm, g in gears.items():
        if nm in ("ring", "sun", "pinion"):
            continue
        hub = COLLAR_R + 1.0 if nm == "gear_c" else BORE_R + 2.2
        if nm == "gear_d":
            hub = gears["pinion"]["spec"]["tip"] + 0.8
        good = deco_ok(nm, gear_poly(g["spec"], 0.0), hub)
        ok &= good
        if not good:
            print("  DECOR FAIL %s" % nm)
    for nm, shp in (("nautilus_1", shape1), ("nautilus_2", shape2)):
        good = deco_ok(nm, shp, HEX_AF / math.sqrt(3) + 1.5)
        ok &= good
        if not good:
            print("  DECOR FAIL %s" % nm)
    print("  decoration confined to its own gear: %s"
          % ("ok" if ok else "see above"))

    # ---- fixed structure ----------------------------------------------
    arms = [capsule((0, 0), pol(47.5, 90 + 120 * i), 9.0) for i in range(3)]
    bridge = unary_union(arms + [Point(0, 0).buffer(8.0)]).simplify(0.02)
    bridge_pts = list(bridge.exterior.coords)[:-1]
    reach = min(47.5 + 4.5 - r_int["tip"], 99)
    print("  bridge overlaps the ring's inner teeth by %.1f mm" % reach)
    can_screws = [pol(39.5, 30 + 120 * i) for i in range(3)]
    for p in can_screws:
        tight = min(dist(p, c) for c in planet_cs) - planet["tip"]
        if tight < 2.0:
            ok = False
            print("  CAN SCREW under a planet (%.2f)" % tight)

    posts_l1 = [nm for nm in gears if gears[nm]["layer"] == 1
                and "planet" not in nm
                and nm not in ("sun", "ring", "gear_c", "gear_d")]

    # ---- motor B pod on the back, behind nautilus 2 --------------------
    pod_ang = math.atan2(c2[1], c2[0]) + math.pi / 2    # screws tangential
    pod_screws = [(c2[0] + s * POD_SCREW_OFF * math.cos(pod_ang),
                   c2[1] + s * POD_SCREW_OFF * math.sin(pod_ang))
                  for s in (1, -1)]
    pod_gap = math.hypot(*c2) - POD_R - CAN_R
    pod_edge = RIM_IN_R - math.hypot(*c2) - POD_R
    good = pod_gap >= 3.0 and pod_edge >= 3.0
    ok &= good
    print("  motor pod B: %.1f mm from the centre can, %.1f mm inside the "
          "rim  %s" % (pod_gap, pod_edge, "ok" if good else "FAIL"))
    bosses = [gears[nm]["c"] for nm in gears if nm not in ("sun", "ring")]
    tight = 1e9
    for p in pod_screws:
        tight = min(tight, dist(p, c2) - CBORE_R - DRIVE_TUBE_R)
        for c in bosses:
            tight = min(tight, dist(p, c) - CBORE_R - BOSS_R)
        for rr in (47.6, 50.6):
            tight = min(tight, abs(math.hypot(*p) - rr) - CBORE_R)
    good = tight >= 1.0
    ok &= good
    print("  pod screws clear every boss, the tube and the rail by %.1f mm"
          "  %s" % (tight, "ok" if good else "FAIL"))
    data = dict(
        MOD=MOD, PANG_DEG=math.degrees(PANG), BACKLASH=BACKLASH,
        PLATE_R=PLATE_R, RIM_IN_R=RIM_IN_R, POST_R=POST_R, BORE_R=BORE_R,
        SHOULDER_R=SHOULDER_R, BOSS_R=BOSS_R, CAP_R=CAP_R, PILOT_R=PILOT_R,
        SCREW_R=SCREW_R, COLLAR_R=COLLAR_R,
        HEX_HUB=hexagon(HEX_AF), HEX_HOLE=hexagon(HEX_AF + 2 * HEX_GAP),
        KEY_HEX=hexagon(KEY_AF), KEY_HOLE=hexagon(KEY_AF + 2 * KEY_GAP),
        KEY_BORE=d_bore(),
        BRIDGE=bridge_pts, CAN_SCREWS=can_screws,
        RING_RAIL=(47.6, 50.6),
        NAUT1=[tuple(p) for p in list(shape1.exterior.coords)[:-1]],
        NAUT2=[tuple(p) for p in list(shape2.exterior.coords)[:-1]],
        NAUT=dict(c1=c1, c2=c2, rot1=rot1, rot2=rot2, holes=naut["holes"]),
        POSTS_L1=[gears[nm]["c"] for nm in posts_l1],
        POSTS_L2=[gears["gear_c"]["c"], gears["gear_d"]["c"]],
        POSTS_TALL=[gears["slow_wheel"]["c"]],
        DRIVE_B=dict(c=c2, shaft_r=DRIVE_SHAFT_R, bore_r=DRIVE_BORE_R,
                     tube_r=DRIVE_TUBE_R, pod_r=POD_R,
                     pod_deg=math.degrees(pod_ang),
                     screw_off=POD_SCREW_OFF, screws=pod_screws),
        CBORE_R=CBORE_R,
        PLANET_POSTS=planet_cs,
        CAPS_L1=[gears[nm]["c"] for nm in posts_l1],
        CAPS_L2=[gears["gear_c"]["c"], gears["gear_d"]["c"],
                 gears["slow_wheel"]["c"], c2],
        GEARS={},
    )
    for nm, g in gears.items():
        s = g["spec"]
        ent = dict(N=s["N"], tip=s["tip"], root=s["root"], c=g["c"],
                   layer=g["layer"], space=space(s, g["phase"]),
                   windows=g.get("windows", []), holes=g.get("holes", []))
        if nm == "ring":
            si = g["spec_int"]
            ent.update(N_int=si["N"], tip_int=si["tip"], root_int=si["root"],
                       space_int=space(si, g["phase_int"]))
        data["GEARS"][nm] = ent
    for key in ("NAUT1", "NAUT2", "BRIDGE"):
        n = len(data[key])
        print("  %s outline: %d segments%s"
              % (key, n, "" if n <= 300 else "  (OVER the 300-line limit)"))
        ok &= n <= 300

    def rnd(o):
        if isinstance(o, float):
            return round(o, 4)
        if isinstance(o, (list, tuple)):
            return type(o)(rnd(v) for v in o)
        if isinstance(o, dict):
            return {k: rnd(v) for k, v in o.items()}
        return o

    lines = ['# GENERATED by gen_layout.py - do not edit. All lengths mm.']
    for k, v in data.items():
        lines.append("%s = %s" % (k, pprint.pformat(rnd(v), width=78,
                                                    compact=True)))
    (HERE / "gearart_data.py").write_text("\n".join(lines) + "\n",
                                          encoding="utf-8", newline="\n")

    print("train A speeds (turns per sun turn; with motor A at 25 rpm):")
    for nm in ("sun", "planet_1", "ring", "gear_a", "gear_h", "gear_b",
               "gear_b2", "gear_c", "gear_d", "gear_f", "gear_g",
               "slow_wheel"):
        print("  %-11s %+.3f   %5.1f rpm" % (nm, speed[nm],
                                             abs(speed[nm]) * 25))
    print("train B: nautilus_2 turns with motor B; nautilus_1 runs at "
          "%.2f..%.2f of it, averaging the same"
          % (1 / NAUT_RATIO, NAUT_RATIO))

    render(gears, polys, speed, nt, shape1, shape2, naut, bridge,
           data, rot1)
    print("LAYOUT %s" % ("OK" if ok else "FAILED"))
    return 0 if ok else 1


def render(gears, polys, speed, nt, shape1, shape2, naut, bridge, data,
           rot1):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, PathPatch
    from matplotlib.path import Path as MPath

    def patch(poly, **kw):
        verts, codes = [], []
        for ring in [poly.exterior] + list(poly.interiors):
            pts = list(ring.coords)
            verts += pts
            codes += [MPath.MOVETO] + [MPath.LINETO] * (len(pts) - 2) \
                + [MPath.CLOSEPOLY]
        return PathPatch(MPath(verts, codes), **kw)

    def decorated(nm, base):
        """Origin-centred outline with its bore, windows and holes."""
        g = gears.get(nm)
        cuts = []
        if nm == "sun":
            cuts.append(Polygon(data["KEY_HOLE"]))
        elif nm.startswith("nautilus"):
            cuts.append(Polygon(data["HEX_HOLE"]) if nm.endswith("2")
                        else Point(0, 0).buffer(BORE_R))
            cuts += [Point(x, y).buffer(r) for x, y, r in naut["holes"]]
        elif nm != "ring":
            cuts.append(Point(0, 0).buffer(BORE_R))
        if g:
            cuts += [Polygon(w) for w in g.get("windows", [])]
            cuts += [Point(x, y).buffer(r) for x, y, r in g.get("holes", [])]
        return base.difference(unary_union(cuts)) if cuts else base

    brass, steel, dark = "#b08d57", "#8f8a80", "#3a3530"
    colour = {"sun": "#d4af6a", "ring": steel, "slow_wheel": "#d4af6a",
              "nautilus_1": "#c9773f", "nautilus_2": "#c9773f",
              "pinion": "#d4af6a"}
    base = {}
    for nm, g in gears.items():
        s = dict(N=g["spec"]["N"], rp=g["spec"]["rp"], tip=g["spec"]["tip"],
                 root=g["spec"]["root"], internal=False)
        if nm == "ring":
            base[nm] = ring_poly(g["spec_int"], g["phase_int"], s,
                                 g["phase"])
        else:
            base[nm] = decorated(nm, gear_poly(s, g["phase"]))
    base["nautilus_1"] = decorated("nautilus_1", shape1)
    base["nautilus_2"] = decorated("nautilus_2", shape2)
    order = [n for n in gears if gears[n]["layer"] == 1] \
        + ["pinion", "slow_wheel", "nautilus_1", "nautilus_2"]

    th2_pose = nt.mate_theta(naut["th_pose"])

    def frame(ax, t, t_b=0.0):
        """t = sun (motor A) turns; t_b = motor B turns."""
        ax.clear()
        ax.set_xlim(-130, 130)
        ax.set_ylim(-130, 130)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.add_patch(Circle((0, 0), PLATE_R, fc=dark, ec="none"))
        ax.add_patch(Circle((0, 0), RIM_IN_R, fc="#221f1c", ec="none"))
        # nautilus 2 is the driver: its body angle on the line of centres
        # falls linearly with motor B; nautilus 1 follows through the mesh
        th2 = (th2_pose - 2 * math.pi * t_b) % (2 * math.pi)
        if th2 < 1e-9:
            th2 = 2 * math.pi
        for nm in order:
            if nm == "nautilus_1":
                p = affinity.translate(affinity.rotate(
                    base[nm], naut["lam"] - nt.mate_theta(th2),
                    origin=(0, 0), use_radians=True), *naut["c1"])
            elif nm == "nautilus_2":
                rot = naut["lam"] + math.pi - th2
                p = affinity.translate(affinity.rotate(
                    base[nm], rot, origin=(0, 0), use_radians=True),
                    *naut["c2"])
            else:
                c = gears[nm]["c"]
                p = affinity.translate(affinity.rotate(
                    base[nm], 2 * math.pi * speed[nm] * t, origin=(0, 0),
                    use_radians=True), c[0], c[1])
            ax.add_patch(patch(p, fc=colour.get(nm, brass), ec="#1a1714",
                               lw=0.4, alpha=0.97))
            if nm == "ring":
                ax.add_patch(patch(bridge, fc="#6d665c", ec="#1a1714",
                                   lw=0.4))
        for c in data["CAPS_L1"] + data["CAPS_L2"]:
            ax.add_patch(Circle(c, CAP_R, fc="#2b2723", ec="#111", lw=0.4))
        for c in data["PLANET_POSTS"] + [(0, 0)]:
            ax.add_patch(Circle(c, 2.8, fc="#2b2723", ec="#111", lw=0.4))

    fig, ax = plt.subplots(figsize=(7, 7), dpi=130)
    fig.subplots_adjust(0, 0, 1, 1)
    fig.patch.set_facecolor("#efece6")
    frame(ax, 0.0)
    fig.savefig(HERE / "preview.png", facecolor=fig.get_facecolor())

    from PIL import Image
    frames = []
    fig2, ax2 = plt.subplots(figsize=(4.6, 4.6), dpi=100)
    fig2.subplots_adjust(0, 0, 1, 1)
    fig2.patch.set_facecolor("#efece6")
    n = 72
    turns = 2.0                # motor A; motor B runs backwards at 0.6x
    for i in range(n):
        frame(ax2, turns * i / n, -0.6 * turns * i / n)
        fig2.canvas.draw()
        buf = fig2.canvas.buffer_rgba()
        frames.append(Image.frombuffer(
            "RGBA", fig2.canvas.get_width_height(), buf).convert(
                "P", palette=Image.ADAPTIVE, colors=48))
    frames[0].save(HERE / "preview.gif", save_all=True,
                   append_images=frames[1:], duration=90, loop=0,
                   optimize=True)
    plt.close("all")


if __name__ == "__main__":
    sys.exit(main())
