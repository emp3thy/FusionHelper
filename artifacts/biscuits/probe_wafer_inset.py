"""Read-only: wafer sheet and cream layer sizes, read from the wafer
document without activating it."""
import adsk.core, adsk.fusion, json
def run(_context: str):
    app = adsk.core.Application.get()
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
        out = {"groove_d": des.userParameters.itemByName("groove_d").expression}
        for b in bodies:
            if b.name in ("wafer_1", "wafer_cream_1", "wafer_cream_2", "wafer_cream_3", "wafer_4"):
                bb = b.boundingBox
                out[b.name] = [round((bb.maxPoint.x - bb.minPoint.x) * 10, 2), round((bb.maxPoint.y - bb.minPoint.y) * 10, 2),
                               "z %.1f-%.1f" % (bb.minPoint.z * 10, bb.maxPoint.z * 10)]
        tl = des.timeline
        out["unhealthy"] = [tl.item(k).name for k in range(tl.count) if tl.item(k).healthState != 0]
        print("FH_RESULT " + json.dumps(out))
