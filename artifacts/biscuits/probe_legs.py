"""Read-only: are leg_1 (+X) and leg_2 (-X) and their sockets identical?
For each leg: volume, tip height, pin under the tip, collar wall present on
+X / -X / +Y at neck height and open on -Y, slot open, tip channel on +Y."""
import adsk.core, adsk.fusion, json
def run(_context: str):
    app = adsk.core.Application.get()
    des = adsk.fusion.Design.cast(app.activeProduct)
    root = des.rootComponent
    by = {b.name: b for b in root.bRepBodies}
    for o in root.occurrences:
        for b in o.component.bRepBodies:
            by[b.name] = b
    inside = adsk.fusion.PointContainment.PointInsidePointContainment
    others = [n for n in by if not n.startswith(("leg", "foot", "print_"))]
    def solid(x, y, z):
        p = adsk.core.Point3D.create(x, y, z)
        return any(by[n].pointContainment(p) == inside for n in others)
    out = {}
    for name in ("leg_1", "leg_2"):
        leg = by[name]
        lb = leg.boundingBox
        cx = (lb.minPoint.x + lb.maxPoint.x) / 2
        cy = (lb.minPoint.y + lb.maxPoint.y) / 2
        tip = lb.minPoint.z
        zc = tip + 0.5057
        zn = zc + 0.5            # neck height, inside the collar
        out[name] = {
            "x_mm": round(cx * 10, 2), "volume_mm3": round(leg.volume * 1000, 2),
            "tip_z_mm": round(tip * 10, 3),
            "pin_under_tip": solid(cx, cy, tip - 0.005),
            "collar_+x": solid(cx + 0.275, cy + 0.05, zn),
            "collar_-x": solid(cx - 0.275, cy + 0.05, zn),
            "collar_+y": solid(cx, cy + 0.275, zn),
            "open_-y": not solid(cx, cy - 0.275, zn),
            "gap_+x_is_air": not solid(cx + 0.245, cy + 0.05, zn),
            "slot_open_below": not solid(cx, cy - 0.45, zc),
            "tip_channel_+y": not solid(cx, cy + 0.49, zc - 0.05),
            "no_channel_+x": solid(cx + 0.49, cy, zc - 0.05),
        }
    out["identical"] = {k: out["leg_1"][k] == out["leg_2"][k] for k in out["leg_1"] if k != "x_mm"}
    print("FH_RESULT " + json.dumps(out))
