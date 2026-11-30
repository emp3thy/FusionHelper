"""Read-only: are the print welds really there? Tip-on-pedestal contact,
rib contact, strut bite, and the layer picture under the ball."""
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
    others = [n for n in by if not n.startswith(("leg", "foot", "print_"))]
    out = {"leg_tip_z_mm": round(tip_z * 10, 3)}
    # what is directly under the tip, 0.05 mm below it
    p = adsk.core.Point3D.create(cx, cy, tip_z - 0.005)
    out["solid_under_tip"] = [n for n in others if by[n].pointContainment(p) == inside]
    # rib contact: a point 0.05 mm outside the ball cone on the hinge axis, 4 mm below centre
    zc = tip_z + 0.4757
    d = 0.40
    r = 0.5657 - d
    for sx, nm in ((1, "rib_plus_x"), (-1, "rib_minus_x")):
        q = adsk.core.Point3D.create(cx + sx * (r + 0.005), cy, zc - d)
        out[nm] = [n for n in others if by[n].pointContainment(q) == inside]
    # same height, 90 degrees round (no rib there): should be air
    q = adsk.core.Point3D.create(cx, cy + (r + 0.005), zc - d)
    out["no_rib_at_plus_y"] = [n for n in others if by[n].pointContainment(q) == inside]
    a = tbm.copy(by["print_brace"]); b = tbm.copy(leg)
    tbm.booleanOperation(a, b, adsk.fusion.BooleanTypes.IntersectionBooleanType)
    out["strut_bite_mm3"] = round(a.volume * 1000, 3)
    print("FH_RESULT " + json.dumps(out))
