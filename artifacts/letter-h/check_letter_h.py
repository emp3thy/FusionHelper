"""Offline check for the standing letter H. No Fusion needed.

Reads the PARAMS table out of letter_h_author.py (by parsing, so `adsk`
is never imported), then:

* builds an independent triangle mesh of the finished part (outline with
  rounded corners, chamfered rims) and compares its volume with the
  closed-form oracles the author script enforces inside Fusion - so a wrong
  formula is caught here, not as a false failure in Fusion;
* reports how far the part can lean before it tips, in both poses;
* writes `letter_h.stl` (print orientation, on its back) and
  `letter_h_preview.png` (the H pose and the I pose).

Usage: python check_letter_h.py            (run from this directory)
"""
import ast
import math
import struct
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ARC_STEPS = 10
PLA_G_CM3 = 1.24


def load_params():
    tree = ast.parse((HERE / "letter_h_author.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if (isinstance(node, ast.Assign)
                and getattr(node.targets[0], "id", "") == "PARAMS"):
            return {n: v for n, v, _ in ast.literal_eval(node.value)}
    raise RuntimeError("PARAMS not found")


def outline(p, inset):
    """Rounded H outline, counter-clockwise, moved inward by `inset`."""
    a, h = p["letter_w"] / 2, p["letter_h"] / 2
    b, t, r = a - p["leg_w"], p["bar_t"] / 2, p["corner_r"]
    verts = [(-a, -h), (-b, -h), (-b, -t), (b, -t), (b, -h), (a, -h),
             (a, h), (b, h), (b, t), (-b, t), (-b, h), (-a, h)]
    pts = []
    n = len(verts)
    for i, v in enumerate(verts):
        d1 = np.sign(np.subtract(v, verts[i - 1]))
        d2 = np.sign(np.subtract(verts[(i + 1) % n], v))
        turn = d1[0] * d2[1] - d1[1] * d2[0]        # +1 convex, -1 concave
        centre = np.array(v) - r * d1 + r * d2
        rho = r - inset if turn > 0 else r + inset
        a0 = math.atan2(-d2[1], -d2[0])
        for k in range(ARC_STEPS + 1):
            ang = a0 + turn * (math.pi / 2) * k / ARC_STEPS
            pts.append((centre[0] + rho * math.cos(ang),
                        centre[1] + rho * math.sin(ang)))
    return pts


def ear_clip(poly):
    """Triangulate a simple counter-clockwise polygon. Returns index triples."""
    idx = list(range(len(poly)))
    tris = []

    def cross(o, u, w):
        return ((poly[u][0] - poly[o][0]) * (poly[w][1] - poly[o][1])
                - (poly[u][1] - poly[o][1]) * (poly[w][0] - poly[o][0]))

    while len(idx) > 3:
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if cross(i0, i1, i2) <= 1e-12:
                continue
            if any(cross(i0, i1, j) > 1e-12 and cross(i1, i2, j) > 1e-12
                   and cross(i2, i0, j) > 1e-12
                   for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((i0, i1, i2))
            del idx[k]
            break
        else:
            raise RuntimeError("ear clipping stalled")
    tris.append(tuple(idx))
    return tris


def build_mesh(p):
    """Triangles (n, 3, 3) in mm, print orientation: back face on z = 0."""
    c, d = p["edge_ch"], p["depth"]
    layers = [(0.0, c), (c, 0.0), (d - c, 0.0), (d, c)]
    rings = [[(x, y, z) for x, y in outline(p, s)] for z, s in layers]
    n = len(rings[0])
    tris = []
    for lo, hi in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            tris.append((lo[i], lo[j], hi[j]))
            tris.append((lo[i], hi[j], hi[i]))
    cap = ear_clip(outline(p, c))
    for i0, i1, i2 in cap:
        tris.append((rings[0][i0], rings[0][i2], rings[0][i1]))   # faces -z
        tris.append((rings[-1][i0], rings[-1][i1], rings[-1][i2]))
    return np.array(tris, dtype=float)


def mesh_volume(tris):
    return float(np.einsum("ij,ij->i", tris[:, 0],
                           np.cross(tris[:, 1], tris[:, 2])).sum() / 6.0)


def oracle_volume(p):
    """The same closed forms as the author script, restated."""
    block = (2 * p["leg_w"] * p["letter_h"]
             + p["bar_t"] * (p["letter_w"] - 2 * p["leg_w"])) * p["depth"]
    fillet = 4 * (1 - math.pi / 4) * p["corner_r"] ** 2 * p["depth"]
    perim = (2 * p["letter_w"] + 4 * p["letter_h"] - 2 * p["bar_t"]
             - 12 * (2 - math.pi / 2) * p["corner_r"])
    c = p["edge_ch"]
    chamfer = 2 * (perim * c * c / 2 - math.pi * c ** 3 / 3)
    return block, fillet, chamfer


def write_stl(tris, path):
    nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    with open(path, "wb") as f:
        f.write(b"letter_h (mm), print orientation".ljust(80, b" "))
        f.write(struct.pack("<I", len(tris)))
        for nv, t in zip(nrm, tris):
            f.write(struct.pack("<12fH", *nv, *t.ravel(), 0))


def render(tris, yaw_deg, pitch_deg, size, scale, light=(-0.45, 0.75, 0.5)):
    """Orthographic z-buffer render. Input is y-up, z toward the viewer."""
    ya, pa = math.radians(yaw_deg), math.radians(pitch_deg)
    ry = np.array([[math.cos(ya), 0, math.sin(ya)], [0, 1, 0],
                   [-math.sin(ya), 0, math.cos(ya)]])
    rx = np.array([[1, 0, 0], [0, math.cos(pa), -math.sin(pa)],
                   [0, math.sin(pa), math.cos(pa)]])
    v = tris @ (rx @ ry).T
    nrm = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    lv = np.array(light) / np.linalg.norm(light)
    shade = 0.38 + 0.62 * np.clip(nrm @ lv, 0, 1)
    w, hgt = size
    img = np.full((hgt, w, 3), 1.0)
    zbuf = np.full((hgt, w), -1e9)
    base = np.array([0.93, 0.47, 0.13])
    lo = v[..., :2].reshape(-1, 2).min(axis=0)
    hi = v[..., :2].reshape(-1, 2).max(axis=0)
    off = np.array([w / 2, hgt / 2]) - scale * (lo + hi) / 2 * np.array([1, -1])
    for t, s, nz in zip(v, shade, nrm[:, 2]):
        if nz <= 0:
            continue
        px = t[:, 0] * scale + off[0]
        py = -t[:, 1] * scale + off[1]
        x0, x1 = max(int(px.min()), 0), min(int(px.max()) + 1, w - 1)
        y0, y1 = max(int(py.min()), 0), min(int(py.max()) + 1, hgt - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5,
                             np.arange(y0, y1 + 1) + 0.5)
        den = ((py[1] - py[2]) * (px[0] - px[2])
               + (px[2] - px[1]) * (py[0] - py[2]))
        if abs(den) < 1e-12:
            continue
        l0 = ((py[1] - py[2]) * (gx - px[2])
              + (px[2] - px[1]) * (gy - py[2])) / den
        l1 = ((py[2] - py[0]) * (gx - px[2])
              + (px[0] - px[2]) * (gy - py[2])) / den
        l2 = 1 - l0 - l1
        z = l0 * t[0, 2] + l1 * t[1, 2] + l2 * t[2, 2]
        sub = zbuf[y0:y1 + 1, x0:x1 + 1]
        hit = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6) & (z > sub)
        sub[hit] = z[hit]
        img[y0:y1 + 1, x0:x1 + 1][hit] = base * s
    return img


def preview(tris, p, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # Standing H: model y is up, the front face (model +z) faces the viewer.
    centred = tris - np.array([0, 0, p["depth"] / 2])
    stand_h = centred + np.array([0, p["letter_h"] / 2, 0])
    # The I pose: a quarter turn about the front-to-back axis.
    quarter = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], dtype=float)
    stand_i = centred @ quarter.T + np.array([0, p["letter_w"] / 2, 0])
    ss, px_mm = 3, 5.0
    fig, axes = plt.subplots(1, 2, figsize=(11, 6.2), dpi=150)
    for ax, mesh, title in (
            (axes[0], stand_h, "On its legs: H   (%g mm tall)" % p["letter_h"]),
            (axes[1], stand_i, "On its side: I   (%g mm tall)" % p["letter_w"])):
        big = render(mesh, -28, 16, (700 * ss, 720 * ss), px_mm * ss)
        img = big.reshape(720, ss, 700, ss, 3).mean(axis=(1, 3))
        ax.imshow(img)
        ax.set_title(title, fontsize=13)
        ax.axis("off")
    fig.suptitle("letter_h: %g x %g x %g mm, both drawn at the same scale"
                 % (p["letter_w"], p["letter_h"], p["depth"]), fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(path)


def main():
    p = load_params()
    assert p["letter_w"] > 2 * p["leg_w"]
    assert p["bar_t"] < p["letter_h"] - 4 * p["corner_r"]
    assert p["corner_r"] < p["leg_w"] / 2
    assert p["edge_ch"] < p["corner_r"]

    tris = build_mesh(p)
    block, fillet, chamfer = oracle_volume(p)
    want = block - fillet - chamfer
    got = mesh_volume(tris)
    print("volume: mesh %.1f mm3, closed form %.1f mm3 (block %.0f - fillet "
          "%.1f - chamfer %.1f), diff %.3f%%"
          % (got, want, block, fillet, chamfer, 100 * abs(got - want) / want))
    if abs(got - want) / want > 0.002:
        raise SystemExit("FAIL: mesh and closed-form volume disagree")

    c = p["edge_ch"]
    half_d = p["depth"] / 2 - c

    def lean(half_base, cg_height):
        return math.degrees(math.atan2(half_base, cg_height))

    print("tip angles (lean needed to topple; centre of mass is central):")
    print("  as H, front/back : %4.1f deg" % lean(half_d, p["letter_h"] / 2))
    print("  as H, sideways   : %4.1f deg"
          % lean(p["letter_w"] / 2 - p["corner_r"], p["letter_h"] / 2))
    print("  as I, front/back : %4.1f deg" % lean(half_d, p["letter_w"] / 2))
    print("  as I, sideways   : %4.1f deg"
          % lean(p["letter_h"] / 2 - p["corner_r"], p["letter_w"] / 2))
    print("mass: %.0f g solid PLA; roughly %.0f-%.0f g at 3 walls / 15%% "
          "infill" % (got / 1000 * PLA_G_CM3, 0.35 * got / 1000 * PLA_G_CM3,
                      0.45 * got / 1000 * PLA_G_CM3))

    write_stl(tris, HERE / "letter_h.stl")
    preview(tris, p, HERE / "letter_h_preview.png")
    print("wrote letter_h.stl (%d triangles) and letter_h_preview.png"
          % len(tris))


if __name__ == "__main__":
    main()
