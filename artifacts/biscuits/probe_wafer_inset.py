"""Read-only: wafer sheet and cream layer sizes, timeline health and an
interference count, read from the wafer document without activating it."""
import adsk.core, adsk.fusion, json
def run(_context: str):
    app = adsk.core.Application.get()
    tbm = adsk.fusion.TemporaryBRepManager.get()
    for i in range(app.documents.count):
        d = app.documents.item(i)
        des = adsk.fusion.Design.cast(d.products.itemByProductType("DesignProductType"))
        if des is None:
            continue
        bodies = [b for b in des.rootComponent.bRepBodies]
        for o in des.rootComponent.occurrences:
            bodies += [b for b in o.component.bRepBodies]
        if not any(b.name.startswith("wafer") for b in bodies):
            continue
        up = des.userParameters
        out = {"groove_d": up.itemByName("groove_d").expression,
               "groove_h": up.itemByName("groove_h").expression, "layers": {}}
        for b in sorted(bodies, key=lambda b: b.boundingBox.minPoint.z):
            if b.name.startswith("wafer"):
                bb = b.boundingBox
                out["layers"][b.name] = "%.1f x %.1f, z %.2f-%.2f" % (
                    (bb.maxPoint.x - bb.minPoint.x) * 10, (bb.maxPoint.y - bb.minPoint.y) * 10,
                    bb.minPoint.z * 10, bb.maxPoint.z * 10)
        clashes = []
        for a in range(len(bodies)):
            for c in range(a + 1, len(bodies)):
                x = tbm.copy(bodies[a]); y = tbm.copy(bodies[c])
                try:
                    tbm.booleanOperation(x, y, adsk.fusion.BooleanTypes.IntersectionBooleanType)
                    v = x.volume
                except RuntimeError:
                    v = 0.0
                if v > 1e-6:
                    clashes.append([bodies[a].name, bodies[c].name, round(v * 1000, 3)])
        out["clashes_mm3"] = clashes
        tl = des.timeline
        out["unhealthy"] = [tl.item(k).name for k in range(tl.count) if tl.item(k).healthState != 0]
        leg = [b for b in bodies if b.name == "leg_1"][0]
        out["leg_tip_z"] = round(leg.boundingBox.minPoint.z * 10, 2)
        print("FH_RESULT " + json.dumps(out))
