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
from shapely.geometry import Point, Polygon, box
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
# second drive: motor B sits behind gear_e and turns it through a key
DRIVE_BOSS_R = 8.0           # plate boss under each motor-driven gear
CAN_R, POD_R = 45.0, 21.0    # rear motor can (A) and motor pod (B)
POD_SCREW_OFF = 15.0         # pod screws either side of the shaft
# rear housing: can + pod + wire channel + control bay, one printed part
HOUSING_DEPTH, HOUSING_WALL, HOUSING_CHANNEL_W = 40.0, 2.0, 16.0
HOUSING_BAY = (-68.0, -100.0, 68.0, -40.0)        # x0, y0, x1, y1
HOUSING_BAY_SCREWS = [(60.0, -92.0), (-60.0, -92.0)]
# parts on the bay's underside: x across, z back from the plate, half
# sizes. Footprints are from memory of typical parts: a 32 mm square PWM
# board hung from its pot, a 13 mm mini toggle, a 20 x 13 USB-C breakout.
HOUSING_CONTROLS = {
    "knob_a": (44.0, 20.0, 16.0, 16.0), "dir_a": (15.0, 12.0, 6.5, 6.5),
    "knob_b": (-44.0, 20.0, 16.0, 16.0), "dir_b": (-15.0, 12.0, 6.5, 6.5),
    "usb_c": (0.0, 30.0, 10.0, 6.5)}
CBORE_R = 3.1

SUN_N, PLANET_N, RING_INT_N, RING_EXT_N = 18, 21, 60, 72
# satellites on the ring's outer teeth: name -> (teeth, angle deg)
SATS = {"gear_a": (39, 130.0), "gear_h": (20, 92.0), "gear_b": (19, 62.0),
        "gear_d": (30, 5.0)}
# train B: motor B's own cluster along the lower-left arc. It never
# touches the ring. gear_e sits on the motor; gear_c carries the hex that
# turns nautilus 1; nautilus 2 idles on gear_m's post.
B_TEETH = {"gear_e": 16, "gear_f": 36, "gear_j": 14, "gear_m": 22,
           "gear_g": 15, "gear_c": 26, "gear_k": 38}
B_TREE = (("gear_f", "gear_e"), ("gear_j", "gear_e"), ("gear_m", "gear_j"),
          ("gear_g", "gear_m"), ("gear_c", "gear_g"), ("gear_k", "gear_c"))
B_C_POLAR = (79.0, 262.0)    # gear_c: radius, angle
B_RADII = {"gear_m": 76.0, "gear_j": 99.0, "gear_e": 91.0, "gear_f": 88.0,
           "gear_k": 88.5}
B2_N, B2_R = 29, 88.0        # second gear on B's branch, at this radius
PINION_N, SLOW_N, SLOW_R = 12, 48, 78.0   # reduction on D's branch
PINION3_N, CROWN_N = 12, 92               # layer 3: 0.75 * (12 + 92) = 78
CROWN_STUB_R = 5.0                        # crown's post on the bridge
NAUT_N, NAUT_RATIO = 35, 2.0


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
    p = math.pi / (2 * g["N"]) - g.get("backlash", BACKLASH) / (2 * g["rp"])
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

    # ---- layer 3: the crown, a big spoked wheel over the centre --------
    # The slow wheel carries a second pinion up to layer 3; the crown
    # rides a stub post on the planet bridge, coaxial with the sun.
    g3, gcr = gspec(PINION3_N), gspec(CROWN_N)
    if abs(g3["rp"] + gcr["rp"] - SLOW_R) > 1e-9:
        raise RuntimeError("crown + pinion do not span the slow wheel radius")
    sc = gears["slow_wheel"]["c"]
    gears["pinion3"] = dict(spec=g3, phase=0.0, c=sc, layer=3)
    polys["pinion3"] = place(gear_poly(g3, 0.0), sc)
    speed["pinion3"] = speed["slow_wheel"]
    ang = math.atan2(-sc[1], -sc[0])
    ph = phase_ext(PINION3_N, 0.0, CROWN_N, ang)
    gears["crown"] = dict(spec=gcr, phase=ph, c=(0.0, 0.0), layer=3)
    polys["crown"] = gear_poly(gcr, ph)
    speed["crown"] = -speed["pinion3"] * PINION3_N / float(CROWN_N)
    ok &= mesh_report("pinion3-crown", g3, gcr, SLOW_R)

    for nm in gears:
        gears[nm]["train"] = "a"

    # ---- train B: seven round gears on motor B, clear of the ring ------
    nt = Nautilus(NAUT_N, NAUT_RATIO)

    def polar_deg(p):
        return math.degrees(math.atan2(p[1], p[0])) % 360.0

    def both(ca, ra, cb, rb_):
        return [circle_x(ca, ra, cb, rb_, +1), circle_x(ca, ra, cb, rb_, -1)]

    def cd_of(a, b):
        return rp(B_TEETH[a]) + rp(B_TEETH[b])

    bc = {"gear_c": pol(*B_C_POLAR)}
    # gear_m is the second nautilus centre: one nautilus centre distance
    # from gear_c, further round to the left
    bc["gear_m"] = min(both((0, 0), B_RADII["gear_m"], bc["gear_c"], nt.cd),
                       key=polar_deg)
    # gear_g links them from outside
    bc["gear_g"] = max(both(bc["gear_c"], cd_of("gear_c", "gear_g"),
                            bc["gear_m"], cd_of("gear_m", "gear_g")),
                       key=lambda p: math.hypot(*p))
    for nm, parent, pick in (("gear_j", "gear_m", min),
                             ("gear_e", "gear_j", min),
                             ("gear_f", "gear_e", min),
                             ("gear_k", "gear_c", max)):
        bc[nm] = pick(both((0, 0), B_RADII[nm], bc[parent],
                           cd_of(nm, parent)), key=polar_deg)
    gears["gear_e"] = dict(spec=gspec(B_TEETH["gear_e"]), phase=0.0,
                           c=bc["gear_e"], layer=1, train="b")
    speed["gear_e"] = 1.0                 # train B speeds: per motor B turn
    for nm, parent in B_TREE:
        g, gp_ = gspec(B_TEETH[nm]), gears[parent]
        c, pc = bc[nm], gp_["c"]
        cd = cd_of(nm, parent)
        if abs(dist(c, pc) - cd) > 1e-6:
            raise RuntimeError("%s is not at mesh distance from %s"
                               % (nm, parent))
        ang = math.atan2(c[1] - pc[1], c[0] - pc[0])
        ph = phase_ext(gp_["spec"]["N"], gp_["phase"], B_TEETH[nm], ang)
        gears[nm] = dict(spec=g, phase=ph, c=c, layer=1, train="b")
        speed[nm] = -speed[parent] * gp_["spec"]["N"] / float(B_TEETH[nm])
        ok &= mesh_report("%s-%s" % (parent[5:], nm[5:]), gp_["spec"], g, cd)
    for nm in B_TEETH:
        polys[nm] = place(gear_poly(gears[nm]["spec"], gears[nm]["phase"]),
                          gears[nm]["c"])

    # ---- nautilus pair on layer 2, part of train B ---------------------
    # nautilus 1 rides gear_c's hex hub; nautilus 2 idles on gear_m's
    # post, above gear_m's spacer collar.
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
    c2 = gears["gear_m"]["c"]
    if abs(dist(c1, c2) - nt.cd) > 1e-6:
        raise RuntimeError("gear_c and gear_m are not a nautilus apart")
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
    meshes += [(parent, nm) for nm, parent in B_TREE]
    meshes += [("pinion3", "crown")]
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
    layer3 = ["pinion3", "crown"]
    meshed = set(meshes) | {(b, a) for a, b in meshes}
    worst = 1e9
    for group in (layer1, layer2, layer3):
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

    # columns that pass through a layer they do not belong to: the slow
    # wheel's tall post through layer 1, the crown's stub through layer 2
    for nm, c, r_col, group, label in (
            ("slow wheel post", gears["slow_wheel"]["c"], SHOULDER_R,
             layer1, "layer 1"),
            ("crown stub", (0.0, 0.0), CROWN_STUB_R, layer2, "layer 2")):
        tight = 1e9
        for b in group:
            cb, rb_ = sweep(b)
            tight = min(tight, dist(c, cb) - rb_ - r_col)
        good = tight >= GAP_MIN
        ok &= good
        print("  %-15s clears %s by %.2f mm  %s"
              % (nm, label, tight, "ok" if good else "FAIL"))
    counts = {"a": 0, "b": 2}            # the nautilus pair is train B's
    for nm, g in gears.items():
        if nm not in ("pinion", "pinion3"):
            counts[g.get("train", "a")] += 1
    good = all(8 <= n <= 12 for n in counts.values())
    ok &= good
    print("  gears per motor: A %d, B %d (want 8 to 12 each)  %s"
          % (counts["a"], counts["b"], "ok" if good else "FAIL"))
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
    deco("gear_d", wins=windows(5, 12.2,
                                gears["gear_d"]["spec"]["root"] - 3, 3.4,
                                twist_deg=36))
    deco("pinion3")
    deco("crown", wins=windows(5, 11.0,
                               gears["crown"]["spec"]["root"] - 4.5, 3.6,
                               twist_deg=18))
    deco("gear_e")
    deco("gear_c", hls=holes(4, 13.3, 1.9, 45))
    deco("gear_f", wins=windows(6, 9.0,
                                gears["gear_f"]["spec"]["root"] - 3, 3.2))
    deco("gear_g")
    deco("gear_j")
    deco("gear_k", wins=windows(7, 9.0,
                                gears["gear_k"]["spec"]["root"] - 3, 2.8,
                                twist_deg=12))
    deco("gear_m", hls=holes(5, 10.9, 1.5, 18))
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
        if nm in ("ring", "sun", "pinion", "pinion3", "gear_e"):
            continue
        hub = (COLLAR_R + 1.0 if nm in ("gear_c", "gear_m")
               else BORE_R + 2.2)
        if nm == "slow_wheel":
            hub = gears["pinion3"]["spec"]["tip"] - 2.0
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
                and nm not in ("sun", "ring", "gear_c", "gear_d",
                               "gear_m", "gear_e")]

    # ---- motor B: drive gear E under a strap, pod behind it ------------
    # E has no post (the motor shaft is there), so a strap from gear_f's
    # post to gear_j's post passes over it, the way the bridge holds the
    # sun. It replaces those two gears' caps.
    ce = gears["gear_e"]["c"]
    strap_posts = [gears["gear_f"]["c"], gears["gear_j"]["c"]]
    strap = unary_union([capsule(ce, p, 9.0) for p in strap_posts]
                        + [Point(ce).buffer(6.0)]).simplify(0.02)
    if strap.geom_type != "Polygon":
        raise RuntimeError("strap is not one piece")
    tight = min(strap.distance(Point(gears[nm]["c"])) - COLLAR_R
                for nm in ("gear_c", "gear_m"))
    good = tight >= GAP_MIN
    ok &= good
    print("  drive strap clears the nautilus hubs by %.1f mm  %s"
          % (tight, "ok" if good else "FAIL"))
    bosses = [gears[nm]["c"] for nm in gears
              if gears[nm]["layer"] == 1
              and nm not in ("sun", "ring", "gear_e")]
    bosses.append(gears["slow_wheel"]["c"])

    def screws_at(a):
        return [(ce[0] + s * POD_SCREW_OFF * math.cos(a),
                 ce[1] + s * POD_SCREW_OFF * math.sin(a)) for s in (1, -1)]

    def screw_room(a):
        room = POD_SCREW_OFF - CBORE_R - DRIVE_BOSS_R
        for p in screws_at(a):
            for c in bosses:
                room = min(room, dist(p, c) - CBORE_R - BOSS_R)
            for rr in (47.6, 50.6):
                room = min(room, abs(math.hypot(*p) - rr) - CBORE_R)
        return room

    # turn the pod's screw axis to wherever its two screws have most room
    pod_ang = max((math.radians(d) for d in range(0, 180, 5)),
                  key=screw_room)
    pod_screws = screws_at(pod_ang)
    pod_gap = math.hypot(*ce) - POD_R - CAN_R
    pod_edge = RIM_IN_R - math.hypot(*ce) - POD_R
    good = pod_gap >= 3.0 and pod_edge >= 3.0
    ok &= good
    print("  motor pod B: %.1f mm from the centre can, %.1f mm inside the "
          "rim  %s" % (pod_gap, pod_edge, "ok" if good else "FAIL"))
    tight = screw_room(pod_ang)
    good = tight >= 1.0
    ok &= good
    print("  pod screws clear every boss and the rail by %.1f mm"
          "  %s" % (tight, "ok" if good else "FAIL"))

    # ---- rear housing: both motors, the controls and power, one part ---
    # Hidden behind the plate. The can (motor A) and pod (motor B) merge
    # with a wire channel and a control bay whose flat underside carries
    # a speed knob and a direction switch per motor plus the USB-C inlet.
    hous = unary_union([Point(0, 0).buffer(CAN_R), Point(ce).buffer(POD_R),
                        capsule((0.0, 0.0), ce, HOUSING_CHANNEL_W),
                        box(*HOUSING_BAY)])
    hous = hous.buffer(6.0).buffer(-6.0)
    if hous.geom_type != "Polygon":
        raise RuntimeError("rear housing is not one piece")
    # any pocket the pieces enclose becomes part of the inside
    hous = Polygon(hous.exterior).simplify(0.05)
    good = Point(0, 0).buffer(PLATE_R - 2.0, quad_segs=64).contains(hous)
    ok &= good
    print("  rear housing stays 2 mm inside the plate edge: %s"
          % ("ok" if good else "FAIL"))
    x0, _y0, x1, _y1 = HOUSING_BAY
    inside = box(x0 + HOUSING_WALL, HOUSING_WALL, x1 - HOUSING_WALL,
                 HOUSING_DEPTH - HOUSING_WALL)
    parts = {nm: box(x - hx, z - hz, x + hx, z + hz)
             for nm, (x, z, hx, hz) in HOUSING_CONTROLS.items()}
    tight = min(a.distance(b) for i, a in enumerate(parts.values())
                for b in list(parts.values())[i + 1:])
    good = all(inside.contains(p) for p in parts.values()) and tight >= 2.0
    ok &= good
    print("  control bay: 5 parts fit, closest pair %.1f mm apart  %s"
          % (tight, "ok" if good else "FAIL"))
    tight = 1e9
    for p in HOUSING_BAY_SCREWS:
        for c in bosses:
            tight = min(tight, dist(p, c) - CBORE_R - BOSS_R)
        if not hous.buffer(-4.5).contains(Point(p)):
            tight = -1.0
    good = tight >= 1.0
    ok &= good
    print("  bay screws clear every boss by %.1f mm  %s"
          % (tight, "ok" if good else "FAIL"))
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
        POSTS_L2=[gears["gear_c"]["c"], gears["gear_d"]["c"],
                  gears["gear_m"]["c"]],
        POSTS_TALL=[gears["slow_wheel"]["c"]],
        DRIVE_B=dict(c=ce, boss_r=DRIVE_BOSS_R, pod_r=POD_R,
                     pod_deg=math.degrees(pod_ang),
                     screw_off=POD_SCREW_OFF, screws=pod_screws),
        STRAP=[tuple(p) for p in list(strap.exterior.coords)[:-1]],
        STRAP_POSTS=strap_posts,
        HOUSING=dict(
            outline=[tuple(p) for p in list(hous.exterior.coords)[:-1]],
            bay=HOUSING_BAY, depth=HOUSING_DEPTH, wall=HOUSING_WALL,
            controls=HOUSING_CONTROLS, bay_screws=HOUSING_BAY_SCREWS),
        CROWN_STUB_R=CROWN_STUB_R,
        CBORE_R=CBORE_R,
        PLANET_POSTS=planet_cs,
        CAPS_L1=[gears[nm]["c"] for nm in posts_l1
                 if nm not in ("gear_f", "gear_j")],
        CAPS_L2=[gears["gear_c"]["c"], gears["gear_d"]["c"],
                 gears["gear_m"]["c"]],
        CAPS_L3=[gears["slow_wheel"]["c"], (0.0, 0.0)],
        GEARS={},
    )
    for nm, g in gears.items():
        s = g["spec"]
        ent = dict(N=s["N"], tip=s["tip"], root=s["root"], c=g["c"],
                   layer=g["layer"], train=g.get("train", "a"),
                   speed=speed[nm], space=space(s, g["phase"]),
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

    for train, label in (("a", "A"), ("b", "B")):
        print("train %s speeds (turns per motor turn; rpm with the motor "
              "at 25):" % label)
        for nm, g in gears.items():
            if g.get("train", "a") == train and nm not in (
                    "planet_2", "planet_3", "pinion", "pinion3"):
                print("  %-11s %3dT  %+.3f   %5.1f rpm"
                      % (nm, g["spec"]["N"], speed[nm],
                         abs(speed[nm]) * 25))
    print("  nautilus_1 turns with gear_c; nautilus_2 runs at %.2f..%.2f "
          "of it, averaging the same" % (1 / NAUT_RATIO, NAUT_RATIO))

    render(gears, speed, nt, shape1, shape2, naut, bridge, strap, data)
    print("LAYOUT %s" % ("OK" if ok else "FAILED"))
    return 0 if ok else 1


def render(gears, speed, nt, shape1, shape2, naut, bridge, strap, data):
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
        if nm in ("sun", "gear_e"):
            cuts.append(Polygon(data["KEY_HOLE"]))
        elif nm.startswith("nautilus"):
            cuts.append(Polygon(data["HEX_HOLE"]) if nm.endswith("1")
                        else Point(0, 0).buffer(BORE_R))
            cuts += [Point(x, y).buffer(r) for x, y, r in naut["holes"]]
        elif nm != "ring":
            cuts.append(Point(0, 0).buffer(BORE_R))
        if g:
            cuts += [Polygon(w) for w in g.get("windows", [])]
            cuts += [Point(x, y).buffer(r) for x, y, r in g.get("holes", [])]
        return base.difference(unary_union(cuts)) if cuts else base

    # train A in brass tones, train B in copper tones, one front wheel pale
    brass, brass_hi, steel, dark = "#b08d57", "#d4af6a", "#8f8a80", "#3a3530"
    copper, copper_hi, pale = "#b46a3c", "#dc8f55", "#e8d3a0"
    colour = {"sun": brass_hi, "ring": steel, "slow_wheel": brass_hi,
              "pinion": brass_hi, "pinion3": pale, "crown": pale,
              "nautilus_1": copper_hi, "nautilus_2": copper_hi,
              "gear_e": copper_hi}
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
    by_layer = {k: [n for n in gears if gears[n]["layer"] == k]
                for k in (1, 2, 3)}
    by_layer[2] += ["nautilus_1", "nautilus_2"]
    edge = dict(ec="#1a1714", lw=0.4)

    def frame(ax, t, t_b=0.0):
        """t = motor A turns; t_b = motor B turns."""
        ax.clear()
        ax.set_xlim(-130, 130)
        ax.set_ylim(-130, 130)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.add_patch(Circle((0, 0), PLATE_R, fc=dark, ec="none"))
        ax.add_patch(Circle((0, 0), RIM_IN_R, fc="#221f1c", ec="none"))
        th1 = (naut["th_pose"]
               - 2 * math.pi * speed["gear_c"] * t_b) % (2 * math.pi)

        def posed(nm):
            if nm == "nautilus_1":
                return affinity.translate(affinity.rotate(
                    base[nm], naut["lam"] - th1, origin=(0, 0),
                    use_radians=True), *naut["c1"])
            if nm == "nautilus_2":
                rot = naut["lam"] + math.pi - nt.mate_theta(th1)
                return affinity.translate(affinity.rotate(
                    base[nm], rot, origin=(0, 0), use_radians=True),
                    *naut["c2"])
            g = gears[nm]
            turns = t_b if g.get("train", "a") == "b" else t
            return affinity.translate(affinity.rotate(
                base[nm], 2 * math.pi * speed[nm] * turns, origin=(0, 0),
                use_radians=True), g["c"][0], g["c"][1])

        def tone(nm):
            if nm in colour:
                return colour[nm]
            return copper if gears[nm].get("train", "a") == "b" else brass

        def caps(spots):
            for c in spots:
                ax.add_patch(Circle(c, CAP_R, fc="#2b2723", ec="#111",
                                    lw=0.4))

        for nm in by_layer[1]:
            ax.add_patch(patch(posed(nm), fc=tone(nm), alpha=0.97, **edge))
        for fixed in (bridge, strap):
            ax.add_patch(patch(fixed, fc="#6d665c", **edge))
        caps(data["CAPS_L1"])
        for c in data["PLANET_POSTS"] + data["STRAP_POSTS"]:
            ax.add_patch(Circle(c, 2.8, fc="#2b2723", ec="#111", lw=0.4))
        for nm in by_layer[2]:
            ax.add_patch(patch(posed(nm), fc=tone(nm), alpha=0.97, **edge))
        caps(data["CAPS_L2"])
        for nm in by_layer[3]:
            ax.add_patch(patch(posed(nm), fc=tone(nm), alpha=0.97, **edge))
        caps(data["CAPS_L3"])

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
    turns = 2.0                # motor A; motor B runs backwards at 0.8x
    for i in range(n):
        frame(ax2, turns * i / n, -0.8 * turns * i / n)
        fig2.canvas.draw()
        buf = fig2.canvas.buffer_rgba()
        frames.append(Image.frombuffer(
            "RGBA", fig2.canvas.get_width_height(), buf).convert(
                "P", palette=Image.ADAPTIVE, colors=64))
    frames[0].save(HERE / "preview.gif", save_all=True,
                   append_images=frames[1:], duration=90, loop=0,
                   optimize=True)
    plt.close("all")


if __name__ == "__main__":
    sys.exit(main())
