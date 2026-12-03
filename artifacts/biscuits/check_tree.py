"""Offline layout check and preview for the Christmas tree (no Fusion)."""
import sys, types, math
from pathlib import Path
here = Path(__file__).parent
for n in ("adsk", "adsk.core", "adsk.fusion", "fusionhelper", "fusionhelper.buildkit"):
    sys.modules[n] = types.ModuleType(n)
setattr(sys.modules["fusionhelper.buildkit"], "BuildCtx", object)
import importlib.util
spec = importlib.util.spec_from_file_location("t", here / "tree_author.py")
assert spec and spec.loader
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
out = m.tr_outline()
print("outline pts", len(out), "y", round(min(y for x, y in out), 2), round(max(y for x, y in out), 2),
      "x", round(max(x for x, y in out), 2))


def edge_dist(px, py, poly):
    best = 1e9
    for i in range(len(poly)):
        x0, y0 = poly[i - 1]; x1, y1 = poly[i]
        dx, dy = x1 - x0, y1 - y0; L = dx * dx + dy * dy
        t = max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / L)) if L else 0
        best = min(best, math.hypot(px - (x0 + dx * t), py - (y0 + dy * t)))
    return best


def signed(px, py, poly):
    d = edge_dist(px, py, poly)
    return -d if m.in_poly(px, py, poly) else d


items = []
for i, (x, y) in enumerate(m.TR_LIGHTS): items.append(("light%d" % (i + 1), x, y, m.TR_LIGHT_R))
for i, (x, y) in enumerate(m.TR_RED): items.append(("red%d" % (i + 1), x, y, m.TR_BAUBLE_R))
for i, (x, y) in enumerate(m.TR_SILVER): items.append(("silver%d" % (i + 1), x, y, m.TR_BAUBLE_R))
for i, (x, y, r) in enumerate(m.TR_EYES): items.append(("eye%d" % (i + 1), x, y, r))
for sx in (1, -1): items.append(("hip%+d" % sx, sx * m.TR_HIP[0], m.TR_HIP[1], 4.1))
tins = m.tr_tinsel(); star = m.tr_star(); sm = m.smile(*m.TR_SMILE)
bad = 0
for nm, x, y, r in items:
    if not nm.startswith("hip") and -signed(x, y, out) - r < 1.3:
        print("EDGE", nm, round(-signed(x, y, out) - r, 2)); bad += 1
    for k, t in enumerate(tins):
        if signed(x, y, t) - r < (0.5 if nm.startswith("hip") else 0.8): print("TINSEL", nm, k + 1, round(signed(x, y, t) - r, 2)); bad += 1
    if signed(x, y, sm) - r < 0.8: print("SMILE", nm, round(signed(x, y, sm) - r, 2)); bad += 1
    if signed(x, y, star) - r < 0.8: print("STAR", nm, round(signed(x, y, star) - r, 2)); bad += 1
for i in range(len(items)):
    for j in range(i + 1, len(items)):
        a, b = items[i], items[j]
        d = math.hypot(a[1] - b[1], a[2] - b[2]) - a[3] - b[3]
        if d < 0.8: print("PAIR", a[0], b[0], round(d, 2)); bad += 1
for k, t in enumerate(tins):
    worst = min(-signed(x, y, out) for x, y in t)
    if worst < 1.3: print("TINSEL-EDGE", k + 1, round(worst, 2)); bad += 1
    if any(m.in_poly(x, y, t) for x, y in sm): print("TINSEL-SMILE", k + 1); bad += 1
print("problems", bad)
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle
fig, ax = plt.subplots(figsize=(6, 8))
ax.add_patch(Polygon(out, fc="#1e783c", ec="k", lw=.4))
ax.add_patch(Polygon(star, fc="#fac828", ec="k", lw=.4, zorder=3))
for t in tins: ax.add_patch(Polygon(t, fc="#cd1e2d", ec="k", lw=.3, zorder=2))
ax.add_patch(Polygon(sm, fc="#111", zorder=3))
col = {"light": "#fad432", "red": "#cd1e2d", "silver": "#c0c4ca", "eye": "#111", "hip": "#888"}
for nm, x, y, r in items:
    ax.add_patch(Circle((x, y), r, fc=[v for k, v in col.items() if nm.startswith(k)][0], ec="k", lw=.3, zorder=4))
ax.set_aspect("equal"); ax.set_xlim(-30, 30); ax.set_ylim(-36, 45); ax.grid(alpha=.2)
fig.savefig(here / "tree_preview.png", dpi=80)
