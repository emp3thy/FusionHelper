"""Small layout engine for exploring alternative gear-art compositions.

Concept level: every gear sits at its exact mesh distance with a real
mesh phase, and the checks below prove the meshes, same-layer clearances,
post columns and reach numerically. It reuses the tooth geometry from
gen_layout.py. It does not design posts, bridges or the housing in
detail; the chosen design gets that treatment in gen_layout.py.
"""
import math
import sys
from pathlib import Path

from shapely import affinity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import gen_layout as G  # noqa: E402

NAUT_TOL = 0.02          # mm a nautilus pair may be off its centre distance
_NAUT_CACHE = {}


def nautilus_shapes(n, ratio=2.0):
    """(Nautilus, driver outline, relieved follower outline) for n teeth."""
    key = (n, ratio)
    if key not in _NAUT_CACHE:
        nt = G.Nautilus(n, ratio)
        s1 = nt.outline().simplify(0.02)
        raw, s2 = G.relieve_nautilus(nt, s1)
        left = G.nautilus_check(nt, s1, s2)
        if left >= 0.002:
            raise RuntimeError("nautilus %dT still interferes: %.4f mm2"
                               % (n, left))
        print("nautilus %dT: centre distance %.3f mm, interference %.3f -> "
              "%.4f mm2" % (n, nt.cd, raw, left))
        _NAUT_CACHE[key] = (nt, s1, s2)
    return _NAUT_CACHE[key]


class Design:
    def __init__(self, key, title):
        self.key, self.title = key, title
        self.g = {}            # name -> gear record, in creation order
        self.meshes = []       # (a, b, "ext" | "int")
        self.nauts = []
        self.fixed = []        # shapely polygons: bridges and straps
        self.planet_names = []
        self.motors = {}       # train -> shaft position
        self.ok = True
        self.log = []

    # ---- construction --------------------------------------------------
    def _add(self, name, n, c, layers, train, phase, speed, axis, label,
             pinion=False, **deco):
        if name in self.g:
            raise ValueError("duplicate gear %s" % name)
        self.g[name] = dict(
            name=name, N=n, spec=G.gspec(n), c=(float(c[0]), float(c[1])),
            layers=tuple(layers), train=train, phase=phase, speed=speed,
            axis=axis, label=label or name, pinion=pinion, deco=deco,
            kind="disc")
        return self.g[name]

    def motor(self, name, n, c, train, label=None, **deco):
        """A gear on a motor shaft: layer 1, no post."""
        return self._add(name, n, c, (1,), train, 0.0, 1.0, "motor", label,
                         **deco)

    def ext(self, name, n, parent, layer=None, ang=None, radius=None,
            at=None, xy=None, about=(0.0, 0.0), label=None, **deco):
        """External gear meshing `parent`. Centre from one of: ang (deg,
        direction from the parent), radius=(R, pick) on a circle about
        `about`, at=<gear> to idle on that gear's post, or xy for its own
        post at a point that must already be at mesh distance."""
        p = self.g[parent]
        cd = p["spec"]["rp"] + G.rp(n)
        axis = "post"
        if ang is not None:
            a = math.radians(ang)
            c = (p["c"][0] + cd * math.cos(a), p["c"][1] + cd * math.sin(a))
        elif radius is not None:
            c = G.circle_x(about, radius[0], p["c"], cd, radius[1])
        elif at is not None:
            c = self.g[at]["c"]
            axis = "stack"
            if abs(G.dist(c, p["c"]) - cd) > 1e-6:
                raise ValueError("%s: post %s is %.4f from %s, mesh needs "
                                 "%.4f" % (name, at, G.dist(c, p["c"]),
                                           parent, cd))
        elif xy is not None:
            c = xy
            if abs(G.dist(c, p["c"]) - cd) > 1e-6:
                raise ValueError("%s: xy is %.4f from %s, mesh needs %.4f"
                                 % (name, G.dist(c, p["c"]), parent, cd))
        else:
            raise ValueError("%s: no placement" % name)
        if layer is None:
            layer = max(p["layers"])
        if layer not in p["layers"]:
            raise ValueError("%s is not on layer %d with %s"
                             % (name, layer, parent))
        th = math.atan2(c[1] - p["c"][1], c[0] - p["c"][0])
        ph = G.phase_ext(p["N"], p["phase"], n, th)
        self.meshes.append((parent, name, "ext"))
        return self._add(name, n, c, (layer,), p["train"], ph,
                         -p["speed"] * p["N"] / float(n), axis, label, **deco)

    def rigid(self, name, n, on, layers, label=None, pinion=True, **deco):
        """A gear printed in one piece with `on`, above it."""
        p = self.g[on]
        return self._add(name, n, p["c"], layers, p["train"], 0.0,
                         p["speed"], "rigid", label, pinion=pinion, **deco)

    def planetary(self, pre, c, sun_n, planet_n, ext_n, train, rot=90.0,
                  labels=("Sun", "Planets", "Ring"), ring_deco=None):
        """Sun on the motor, three planets on fixed posts, ring as output."""
        int_n = sun_n + 2 * planet_n
        if (sun_n + int_n) % 3:
            raise ValueError("planets cannot be equally spaced")
        sun = self.motor(pre + "sun", sun_n, c, train, labels[0])
        st = G.rp(sun_n) + G.rp(planet_n)
        phs, pcs = [], []
        for i in range(3):
            nm = "%splanet_%d" % (pre, i + 1)
            self.ext(nm, planet_n, sun["name"], ang=rot + 120.0 * i,
                     label=labels[1])
            g = self.g[nm]
            a = math.radians(rot + 120.0 * i)
            phs.append(G.phase_int(planet_n, g["phase"], int_n, a))
            pcs.append(g["c"])
            self.planet_names.append(nm)
        per = 2 * math.pi / int_n
        if max(min(abs(p - phs[0]), per - abs(p - phs[0])) for p in phs) \
                > 1e-9:
            raise RuntimeError("planet stations disagree on ring phase")
        ring = self._add(pre + "ring", ext_n, c, (1,), train, 0.0,
                         -sun_n / float(int_n), "float", labels[2],
                         **(ring_deco or {}))
        ring.update(kind="ring", spec_int=G.gspec(int_n, internal=True),
                    phase_int=phs[0], N_int=int_n,
                    r_in=G.rp(int_n) - G.ADD, r_out=ring["spec"]["tip"])
        for i in range(3):
            self.meshes.append(("%splanet_%d" % (pre, i + 1), pre + "ring",
                                "int"))
        arms = [G.capsule(c, p, 9.0) for p in pcs]
        self.fixed.append(unary_union(arms + [Point(c).buffer(8.0)])
                          .simplify(0.05))
        return ring

    def annulus(self, name, int_n, r_out, c, parent, label=None,
                backlash=None):
        """A ring with internal teeth only, driven by the external gear
        `parent` that sits inside it. `backlash` thins the ring's teeth
        by more than the usual amount, to give the ring radial freedom."""
        p = self.g[parent]
        cd = G.rp(int_n) - p["spec"]["rp"]
        if abs(G.dist(c, p["c"]) - cd) > 1e-6:
            raise ValueError("%s: %s is not at internal mesh distance"
                             % (name, parent))
        th = math.atan2(p["c"][1] - c[1], p["c"][0] - c[0])
        si = G.gspec(int_n, internal=True)
        if backlash is not None:
            si["backlash"] = backlash
        ring = self._add(name, int_n, c, (1,), p["train"], 0.0,
                         p["speed"] * p["N"] / float(int_n), "float", label)
        ring.update(kind="ring", spec=None, spec_int=si, N_int=int_n,
                    phase_int=G.phase_int(p["N"], p["phase"], int_n, th),
                    r_in=si["tip"], r_out=r_out)
        self.meshes.append((parent, name, "int"))
        return ring

    def inner(self, name, n, ring, ang, label=None, **deco):
        """External gear on a fixed post inside annulus `ring`, driven by
        it, at direction `ang` (deg) from the ring's centre."""
        r = self.g[ring]
        cd = G.rp(r["N_int"]) - G.rp(n)
        th = math.radians(ang)
        c = (r["c"][0] + cd * math.cos(th), r["c"][1] + cd * math.sin(th))
        ph = th + (r["phase_int"] - th) * r["N_int"] / float(n) - math.pi / n
        self.meshes.append((name, ring, "int"))
        return self._add(name, n, c, (1,), r["train"],
                         G.wrap(ph, 2 * math.pi / n),
                         r["speed"] * r["N_int"] / float(n), "post", label,
                         **deco)

    def nautilus(self, name, n, drive, idle_at, layer, labels=None):
        """A log-spiral pair: one rides `drive`'s hub, the other idles on
        `idle_at`'s post."""
        nt, s1, s2 = nautilus_shapes(n)
        c1, c2 = self.g[drive]["c"], self.g[idle_at]["c"]
        off = abs(G.dist(c1, c2) - nt.cd)
        if off > NAUT_TOL:
            raise ValueError("%s: posts are %.3f mm off the nautilus centre "
                             "distance %.3f" % (name, off, nt.cd))
        self.nauts.append(dict(
            name=name, n=n, nt=nt, s1=s1, s2=s2, c1=c1, c2=c2, layer=layer,
            drive=drive, train=self.g[drive]["train"],
            speed=self.g[drive]["speed"], off=off,
            labels=labels or ("Nautilus, driving", "Nautilus, driven")))

    def bar(self, names):
        """A retaining bar from post to post, passing over the motor-driven
        gears named between the posts. An (x, y) entry is a standoff."""
        cs = [self.g[n]["c"] if isinstance(n, str) else n for n in names]
        self.fixed.append(unary_union(
            [G.capsule(p, q, 9.0) for p, q in zip(cs, cs[1:])]
            + [Point(c).buffer(6.0) for c in cs]).simplify(0.05))

    # ---- geometry ------------------------------------------------------
    def decoration(self, g):
        """(windows, holes) in the gear's own frame, sized from the gear."""
        if g["kind"] == "ring" or g["pinion"]:
            return [], []
        d = g["deco"]
        root = g["spec"]["root"]
        hub = d.get("hub", G.BORE_R + 2.6)
        for o in self.g.values():
            if o["axis"] == "rigid" and o["c"] == g["c"] \
                    and min(o["layers"]) == max(g["layers"]) + 1:
                hub = max(hub, o["spec"]["tip"] + 0.8)
        idx = list(self.g).index(g["name"])
        if d.get("plain"):
            return [], []
        n = g["N"]
        r_out = root - d.get("rim", 3.0)
        if n >= 30 or d.get("spokes"):
            r_in = max(hub + 1.6, 8.5)
            if r_out - r_in >= 5.0:
                k = d.get("spokes", 5 if n < 40 else 6 if n < 60
                          else 7 if n < 80 else 8)
                return G.windows(k, r_in, r_out,
                                 d.get("spoke_w", 2.8 + root / 45.0),
                                 twist_deg=(idx * 17) % 60), []
        r_lo, r_hi = hub + 0.8, root - 2.2
        if n >= 17 and r_hi - r_lo >= 2.6:
            k = 3 if n < 22 else 4 if n < 26 else 5
            r_mid = (r_lo + r_hi) / 2.0
            r_h = min((r_hi - r_lo) / 2.0,
                      r_mid * math.sin(math.pi / k) - 0.9)
            if r_h >= 1.2:
                return [], G.holes(k, r_mid, r_h, (idx * 23) % 90)
        return [], []

    def poly(self, g):
        """Outline with teeth, bore and decoration, at the origin."""
        if "poly" in g:
            return g["poly"]
        if g["kind"] == "ring":
            # fine inner circle: a coarse one leaves a skin of material
            # across the mouth of every internal tooth space
            body = G.disc(g["r_out"]).difference(G.disc(g["r_in"], n=1440))
            si = g["spec_int"]
            cuts = [Polygon(G.space(si, g["phase_int"]
                                    + 2 * math.pi * k / si["N"]))
                    for k in range(si["N"])]
            if g["spec"] is not None:
                se = g["spec"]
                cuts += [Polygon(G.space(se, g["phase"]
                                         + 2 * math.pi * k / se["N"]))
                         for k in range(se["N"])]
            g["poly"] = body.difference(unary_union(cuts))
            return g["poly"]
        p = G.gear_poly(g["spec"], g["phase"])
        wins, hls = self.decoration(g)
        cuts = [Polygon(w) for w in wins]
        cuts += [Point(x, y).buffer(r) for x, y, r in hls]
        if g["axis"] == "motor":
            cuts.append(Polygon(G.hexagon(G.KEY_AF + 2 * G.KEY_GAP)))
        else:
            cuts.append(Point(0, 0).buffer(g["deco"].get("bore", G.BORE_R)))
        g["poly"] = p.difference(unary_union(cuts))
        return g["poly"]

    def placed(self, g):
        return affinity.translate(self.poly(g), g["c"][0], g["c"][1])

    # ---- checks --------------------------------------------------------
    def say(self, text, good=True):
        self.ok &= bool(good)
        self.log.append("  %s%s" % (text, "" if good else "   <-- FAIL"))

    def rotors(self):
        out = []
        for g in self.g.values():
            if g["kind"] == "ring":
                out.append((g["name"], g["c"], g["r_in"], g["r_out"],
                            g["layers"]))
            else:
                out.append((g["name"], g["c"], 0.0, g["spec"]["tip"],
                            g["layers"]))
        for nz in self.nauts:
            r = nz["nt"].big + G.ADD
            out.append((nz["name"] + "_1", nz["c1"], 0.0, r, (nz["layer"],)))
            out.append((nz["name"] + "_2", nz["c2"], 0.0, r, (nz["layer"],)))
        return out

    @staticmethod
    def gap(a, b):
        """Clearance between two rotors (ring aware)."""
        d = G.dist(a[1], b[1])
        if a[2] > 0.0 and b[2] > 0.0:
            return d - a[3] - b[3]
        if a[2] > 0.0 or b[2] > 0.0:
            ring, disc = (a, b) if a[2] > 0.0 else (b, a)
            return max(d - ring[3] - disc[3], ring[2] - d - disc[3])
        return d - a[3] - b[3]

    def check(self):
        print("== %s: %s" % (self.key, self.title))
        g = self.g
        # 1 meshes: line-of-action margins, then the posed outlines
        for a, b, kind in self.meshes:
            ga, gb = g[a], g[b]
            if kind == "ext":
                good = G.mesh_report("%s-%s" % (a, b), ga["spec"],
                                     gb["spec"], G.dist(ga["c"], gb["c"]))
            else:
                good = G.mesh_report("%s-%s" % (a, b), ga["spec"],
                                     gb["spec_int"],
                                     G.dist(ga["c"], gb["c"]), internal=True)
            self.ok &= good
            pa, pb = self.placed(ga), self.placed(gb)
            ia, sep = pa.intersection(pb).area, pa.distance(pb)
            if ia > 1e-6 or sep < 0.03:
                self.say("mesh %s x %s overlap %.5f mm2, gap %.3f"
                         % (a, b, ia, sep), False)
        self.say("%d meshes: outlines clear at the assembled pose"
                 % len(self.meshes))
        # 2 same-layer clearance between rotors that do not mesh
        meshed = {(a, b) for a, b, _k in self.meshes}
        meshed |= {(b, a) for a, b in meshed}
        for nz in self.nauts:
            meshed |= {(nz["name"] + "_1", nz["name"] + "_2"),
                       (nz["name"] + "_2", nz["name"] + "_1")}
        rot = self.rotors()
        worst = (1e9, "", "")
        for i, a in enumerate(rot):
            for b in rot[i + 1:]:
                if (a[0], b[0]) in meshed or not set(a[4]) & set(b[4]):
                    continue
                if G.dist(a[1], b[1]) < 1e-6 and (a[2] > 0 or b[2] > 0):
                    continue          # sun inside its own ring
                gp = self.gap(a, b)
                if gp < worst[0]:
                    worst = (gp, a[0], b[0])
                if gp < G.GAP_MIN:
                    self.say("CLASH %s / %s gap %.2f mm" % (a[0], b[0], gp),
                             False)
        self.say("tightest gap between gears that do not mesh: %.2f mm "
                 "(%s / %s)" % worst)
        # 3 posts that pass through lower layers
        tight = (1e9, "")
        cols = [(x["name"], x["c"], min(x["layers"])) for x in g.values()
                if x["axis"] == "post" and min(x["layers"]) > 1]
        for nm, c, top in cols:
            for b in rot:
                if not any(k < top for k in b[4]):
                    continue
                gp = self.gap((nm, c, 0.0, G.SHOULDER_R, ()), b)
                if gp < tight[0]:
                    tight = (gp, "%s post / %s" % (nm, b[0]))
                if gp < G.GAP_MIN:
                    self.say("POST %s hits %s (%.2f mm)" % (nm, b[0], gp),
                             False)
        if cols:
            self.say("posts through lower layers clear by %.2f mm (%s)"
                     % tight)
        for x in g.values():
            if x["axis"] == "stack":
                below = [o for o in g.values() if o["c"] == x["c"]
                         and max(o["layers"]) < min(x["layers"])]
                if not below:
                    self.say("%s has no post under it" % x["name"], False)
        # 4 reach, 5 counts, 6 layers
        far = max(G.dist((0, 0), r[1]) + r[3] for r in rot)
        self.say("outermost reach %.2f mm (limit %.1f)" % (far, G.FIELD_R),
                 far <= G.FIELD_R)
        counts = self.counts()
        self.say("gears per motor: A %d, B %d (want 8 to 12)"
                 % (counts["a"], counts["b"]),
                 all(8 <= v <= 12 for v in counts.values()))
        used = sorted({k for r in rot for k in r[4]})
        self.say("layers used: %s" % used, used == [1, 2, 3])
        # a motor pod (radius POD_R) must stay 3 mm inside the rim
        lim = G.RIM_IN_R - G.POD_R - 3.0
        for t, c in sorted(self.motors.items()):
            r = G.dist((0, 0), c)
            self.say("motor %s shaft at r %.1f mm (pod fits to %.1f)"
                     % (t.upper(), r, lim), r <= lim)
        # a bar or bridge is a fixed part in the gap just above layer 1.
        # What passes through that gap: transfer pinions (full tooth
        # profile), the spacer collars under other stacked gears, and the
        # posts of gears that sit on layer 2 or 3.
        for f in self.fixed:
            for x in g.values():
                if min(x["layers"]) == 1 or x["axis"] == "float":
                    continue
                if x["axis"] == "rigid":
                    if min(x["layers"]) != 2:
                        continue
                    r = x["spec"]["tip"] if x["pinion"] else G.COLLAR_R
                else:
                    r = G.COLLAR_R if x["axis"] == "stack" else G.SHOULDER_R
                gp = f.distance(Point(x["c"])) - r
                if gp < G.GAP_MIN:
                    self.say("BAR crosses %s (%.2f mm)" % (x["name"], gp),
                             False)
        lands = [(x["name"], G.tip_land(x["spec"])) for x in g.values()
                 if x["spec"] is not None]
        nm, land = min(lands, key=lambda t: t[1])
        self.say("thinnest tooth tip %.2f mm (%s)" % (land, nm), land > 0.45)
        for nz in self.nauts:
            self.say("%s: posts %.4f mm off the ideal centre distance"
                     % (nz["name"], nz["off"]))
        print("\n".join(self.log))
        print("  %s %s" % (self.key, "OK" if self.ok else "FAILED"))
        return self.ok

    def counts(self):
        out = {"a": 0, "b": 0}
        for x in self.g.values():
            if not x["pinion"]:
                out[x["train"]] += 1
        for nz in self.nauts:
            out[nz["train"]] += 2
        return out

    def teeth(self):
        ns = set()
        for x in self.g.values():
            ns.add(x["N"])
            if x["kind"] == "ring":
                ns.add(x["N_int"])
        return sorted(ns)

    def caps(self):
        """Cap positions per layer: the top gear on each fixed post."""
        tops = {}
        for x in self.g.values():
            if x["axis"] in ("motor", "float") or x["name"] in \
                    self.planet_names:
                continue
            k = (round(x["c"][0], 3), round(x["c"][1], 3))
            tops[k] = max(tops.get(k, 0), max(x["layers"]))
        for nz in self.nauts:
            for c in (nz["c1"], nz["c2"]):
                k = (round(c[0], 3), round(c[1], 3))
                tops[k] = max(tops.get(k, 0), nz["layer"])
        out = [[], [], []]
        for k, top in tops.items():
            out[top - 1].append(list(k))
        return out

    # ---- preview for the designer --------------------------------------
    def preview(self, path, labels=True):
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Circle, PathPatch
        from matplotlib.path import Path as MPath

        def patch(poly, **kw):
            verts, codes = [], []
            for r in [poly.exterior] + list(poly.interiors):
                xy = list(r.coords)
                verts += xy
                codes += [MPath.MOVETO] + [MPath.LINETO] * (len(xy) - 2) \
                    + [MPath.CLOSEPOLY]
            return PathPatch(MPath(verts, codes), **kw)

        tone = {("a", 1): "#b08d57", ("a", 2): "#dcb96f", ("a", 3): "#ead8a8",
                ("b", 1): "#b46a3c", ("b", 2): "#e09558", ("b", 3): "#f3c9a6"}
        fig, ax = plt.subplots(figsize=(7, 7), dpi=110)
        ax.add_patch(Circle((0, 0), G.PLATE_R, color="#39332d"))
        ax.add_patch(Circle((0, 0), G.RIM_IN_R, color="#1e1b18"))
        for layer in (1, 2, 3):
            for x in self.g.values():
                if max(x["layers"]) == layer:
                    ax.add_patch(patch(self.placed(x), lw=0.3, ec="#12100e",
                                       fc=tone[(x["train"], layer)],
                                       alpha=0.93))
            if layer == 1:
                for f in self.fixed:
                    ax.add_patch(patch(f, fc="#6c665e", ec="#12100e", lw=0.3))
            for nz in self.nauts:
                if nz["layer"] == layer:
                    nt = nz["nt"]
                    lam = math.atan2(nz["c2"][1] - nz["c1"][1],
                                     nz["c2"][0] - nz["c1"][0])
                    for s, c, r in (
                            (nz["s1"], nz["c1"], lam - math.pi),
                            (nz["s2"], nz["c2"],
                             lam + math.pi - nt.mate_theta(math.pi))):
                        p = affinity.translate(affinity.rotate(
                            s, r, origin=(0, 0), use_radians=True), *c)
                        ax.add_patch(patch(p, lw=0.3, ec="#12100e",
                                           fc=tone[(nz["train"], layer)],
                                           alpha=0.93))
        for x in self.g.values() if labels else ():
            ax.text(x["c"][0], x["c"][1], "%s\n%d" % (x["name"], x["N"]),
                    fontsize=4.5, ha="center", va="center", color="#00e0ff")
        ax.set_xlim(-128, 128)
        ax.set_ylim(-128, 128)
        ax.set_aspect("equal")
        ax.axis("off")
        fig.savefig(path, bbox_inches="tight", pad_inches=0.02)
        plt.close(fig)
