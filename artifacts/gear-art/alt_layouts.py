"""Three alternative two-motor compositions for the 250 mm gear-art piece.

    python artifacts/gear-art/alt_layouts.py [preview_dir]

Each design is built with alt_engine.Design, which places every gear at
its exact mesh distance and proves the meshes and clearances. Exits
non-zero unless all three pass. With a directory argument it also writes
one labelled PNG per design for the designer to look at.
"""
import math
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import gen_layout as G  # noqa: E402
from alt_engine import Design  # noqa: E402


RING_BACKLASH = 0.35     # the outer ring's teeth are thinned this much
CENTRE_BORE_R = 5.2      # centre wheel runs on the post's 10 mm shoulder


def astrolabe():
    """Concentric: motor B turns a great outer ring, motor A the centre."""
    d = Design("astrolabe", "Astrolabe")
    # train B: a pinion inside the 144-tooth outer ring, low on the plate
    d.motor("b_drive", 16, G.pol(96.0, 270.0), "b", "Drive pinion, on motor B")
    d.annulus("b_ring", 144, 116.0, (0.0, 0.0), "b_drive", "Outer ring",
              backlash=RING_BACKLASH)
    for nm, n, ang, lab in (("b_i1", 24, 210.0, "Idler 1"),
                            ("b_i2", 18, 150.0, "Idler 2"),
                            ("b_i3", 30, 90.0, "Idler 3"),
                            ("b_i4", 20, 30.0, "Idler 4"),
                            ("b_i5", 36, 330.0, "Idler 5, with tall pinion")):
        d.inner(nm, n, "b_ring", ang, lab)
    d.ext("b_j", 14, "b_i4", ang=225.0, label="Follower on idler 4")
    # train A: a pinion beside the 40-tooth centre wheel, and its satellites
    d.motor("a_drive", 14, G.pol(G.rp(14) + G.rp(40), 240.0), "a",
            "Drive pinion, on motor A")
    d.ext("a_centre", 40, "a_drive", ang=60.0, label="Centre wheel",
          bore=CENTRE_BORE_R, hub=G.COLLAR_R + 1.0)
    for nm, n, ang, lab in (("a_s1", 32, 180.0, "Satellite 1, with pinion"),
                            ("a_s2", 24, 120.0, "Satellite 2"),
                            ("a_s3", 28, 60.0, "Satellite 3"),
                            ("a_s4", 16, 0.0, "Satellite 4"),
                            ("a_s5", 20, 300.0, "Satellite 5")):
        d.ext(nm, n, "a_centre", ang=ang, label=lab)
    d.ext("a_t", 14, "a_s2", ang=150.0, label="Follower on satellite 2")
    # layer 2: motor A's slow wheel, coaxial with the centre wheel
    d.rigid("a_p2", 12, "a_s1", (2,), "pinion")
    d.ext("a_slow", 60, "a_p2", at="a_centre", label="Slow wheel",
          spokes=6, spoke_w=3.4, hub=G.COLLAR_R + 1.0)
    # layer 3: motor B's halo, coaxial again, through a tall pinion
    d.rigid("b_p3", 12, "b_i5", (2, 3), "tall pinion")
    d.ext("b_halo", 96, "b_p3", layer=3, at="a_centre", label="Halo",
          spokes=4, spoke_w=4.0, rim=2.6, hub=7.0)
    d.bar(("a_s5", "a_drive", G.pol(62.0, 222.0)))
    d.bar((G.pol(98.0, 254.0), "b_drive", G.pol(98.0, 286.0)))
    d.motors = {"a": d.g["a_drive"]["c"], "b": d.g["b_drive"]["c"]}
    return d


def twin():
    """Two planetary cores on a diagonal; their final wheels share the
    centre post and turn against each other."""
    d = Design("twin", "Twin Orbits")
    core_r = 54.0
    for t, base in (("a", 135.0), ("b", 315.0)):
        ring = t + "_ring"
        d.planetary(t + "_", G.pol(core_r, base), 12, 15, 54, t,
                    rot=base + 60.0,
                    labels=("Sun, on motor %s" % t.upper(), "Planets, three",
                            "Ring"))
        d.ext(t + "_out", 16, ring, ang=base + 6.0, label="Outer satellite")
        d.ext(t + "_side", 36, ring, ang=base - 95.0, label="Side satellite")
        d.ext(t + "_tail", 20, t + "_side", ang=base - 165.0,
              label="Follower on the side satellite")
        d.ext(t + "_far", 30, ring, ang=base + 78.0, label="Far satellite")
        d.ext(t + "_far2", 18, t + "_far", ang=base + 145.0,
              label="Follower on the far satellite")
    # motor A's wheel on layer 2 at the centre, from a pinion on gear a_d
    d.ext("a_d", 24, "a_ring", radius=(G.rp(12) + G.rp(44), 1),
          label="Link gear, with pinion")
    d.rigid("a_p2", 12, "a_d", (2,), "pinion")
    d.ext("a_wheel", 44, "a_p2", xy=(0.0, 0.0), label="Centre wheel",
          spokes=5)
    # motor B's wheel on layer 3, same post, from a tall pinion on b_d
    d.ext("b_d", 24, "b_ring", radius=(G.rp(12) + G.rp(56), 1),
          label="Link gear, with tall pinion")
    d.rigid("b_p3", 12, "b_d", (2, 3), "tall pinion")
    d.ext("b_wheel", 56, "b_p3", layer=3, at="a_wheel", label="Front wheel",
          spokes=5, spoke_w=3.2, rim=2.6)
    d.motors = {"a": d.g["a_sun"]["c"], "b": d.g["b_sun"]["c"]}
    return d


def yinyang():
    """Two commas chasing each other. Each train is a head carrying three
    wheels on one post, and a tail of shrinking gears that curls round the
    other train's head. The motor is at the tip of the tail."""
    d = Design("yinyang", "Yin and Yang")
    h = 54.0
    head_n, tail = 64, (30, 24, 19, 15, 12)       # tail from head to tip
    cone2, cone3 = (38, 56), (50, 44)             # (on tail 1, on the head)
    head_c, other = (0.0, h), (0.0, -h)
    hug = G.rp(head_n) + G.ADD + 1.5              # tail tips' gap to a head
    pts, prev, prev_n = [], head_c, head_n
    for n in tail:
        cd = G.rp(prev_n) + G.rp(n)
        rho = hug + G.rp(n) + G.ADD
        both = [G.circle_x(other, rho, prev, cd, pk) for pk in (1, -1)]
        # first tail gear: the left one; after that keep curling downward
        pts.append(min(both, key=lambda p: p[0] if not pts else p[1]))
        prev, prev_n = pts[-1], n
    drive = 3                                     # motor on tail gear 3
    for t, s in (("a", 1.0), ("b", -1.0)):
        cs = [(s * x, s * y) for x, y in pts]
        name = lambda i: "%s_t%d" % (t, i)        # noqa: E731
        d.motor(name(drive), tail[drive - 1], cs[drive - 1], t,
                "Tail gear %d, on motor %s" % (drive, t.upper()))
        for i in range(drive + 1, len(tail) + 1):          # out to the tip
            d.ext(name(i), tail[i - 1], name(i - 1), xy=cs[i - 1],
                  label="Tail gear %d" % i)
        for i in range(drive - 1, 0, -1):                  # in to the head
            d.ext(name(i), tail[i - 1], name(i + 1), xy=cs[i - 1],
                  label="Tail gear %d" % i)
        d.ext(t + "_head", head_n, t + "_t1", xy=(0.0, s * h),
              label="Head, back wheel", spokes=8)
        d.rigid(t + "_c2", cone2[0], t + "_t1", (2,),
                "Middle step on tail gear 1", pinion=False)
        d.ext(t + "_w2", cone2[1], t + "_c2", at=t + "_head",
              label="Head, middle wheel", spokes=7, rim=2.6)
        d.rigid(t + "_c3", cone3[0], t + "_t1", (3,),
                "Front step on tail gear 1", pinion=False, spokes=5)
        d.ext(t + "_w3", cone3[1], t + "_c3", at=t + "_head",
              label="Head, front wheel", spokes=5, rim=2.6, hub=7.0)
        d.ext(t + "_eye", 18, t + "_head", ang=155.0 if s > 0 else 335.0,
              label="Satellite on the head")
        d.bar((name(drive - 1), name(drive), name(drive + 1)))
    d.motors = {"a": d.g["a_t3"]["c"], "b": d.g["b_t3"]["c"]}
    return d


DESIGNS = (astrolabe, twin, yinyang)


def main(argv):
    ok = True
    built = []
    for make in DESIGNS:
        d = make()
        ok &= d.check()
        built.append(d)
        if len(argv) > 1:
            out = Path(argv[1]) / ("alt_%s.png" % d.key)
            d.preview(out)
            print("  wrote %s" % out)
        print("  teeth: %s" % d.teeth())
    print("ALTERNATIVES %s" % ("OK" if ok else "FAILED"))
    return built, ok


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv)[1] else 1)
