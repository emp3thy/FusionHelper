"""Read-only: what holds leg_1 while it prints? The support pin under the
ball tip, and where each scaffold piece bites the leg (height and volume).
Also confirms there is NO rib or tab contact left in the joint."""
import adsk.core, adsk.fusion, json
def run(_context: str):
    app = adsk.core.Application.get()
    des = adsk.fusion.Design.cast(app.activeProduct)
    root = des.rootComponent
    by = {b.name: b for b in root.bRepBodies}
    for o in root.occurrences:
        for b in o.component.bRepBodies:
            by[b.name] = b
    tbm = adsk.fusion.TemporaryBRepManager.get()
    inside = adsk.fusion.PointContainment.PointInsidePointContainment
    leg = by["leg_1"]
    lb = leg.boundingBox
    cx = (lb.minPoint.x + lb.maxPoint.x) / 2
    cy = lb.minPoint.y + 0.4
    tip_z = lb.minPoint.z
    zc = tip_z + 0.5057
    others = [n for n in by if not n.startswith(("leg", "foot", "print_"))]
    out = {"leg_tip_z_mm": round(tip_z * 10, 3), "hip_z_mm": round(zc * 10, 2)}
    def solid(x, y, z):
        p = adsk.core.Point3D.create(x, y, z)
        return [n for n in others if by[n].pointContainment(p) == inside]
    out["pin_under_tip_centre"] = solid(cx, cy, tip_z - 0.005)
    out["air_under_tip_edge_0.55mm_out"] = solid(cx + 0.055, cy, tip_z - 0.005)
    d = 0.40
    out["rib_plus_x_should_be_empty"] = solid(cx + (0.5657 - d) + 0.005, cy, zc - d)
    out["tab_plus_y_should_be_empty"] = solid(cx, cy + 0.34, zc + 0.31)
    bites = []
    for n in sorted(by):
        if not n.startswith("print_brace"):
            continue
        a = tbm.copy(by[n]); b = tbm.copy(leg)
        try:
            tbm.booleanOperation(a, b, adsk.fusion.BooleanTypes.IntersectionBooleanType)
            v = a.volume
        except RuntimeError:
            v = 0.0
        if v > 1e-7:
            bb = a.boundingBox
            bites.append([n, round(v * 1000, 3), "z %.1f-%.1f" % (bb.minPoint.z * 10, bb.maxPoint.z * 10)])
    out["strut_bites_[piece, mm3, height]"] = bites
    print("FH_RESULT " + json.dumps(out))
