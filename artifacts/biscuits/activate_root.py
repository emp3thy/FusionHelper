"""Make the document whose root component id matches ROOT_ID the active
tab again (used to hand Fusion back to another session as found)."""
import adsk.core, adsk.fusion, json
ROOT_ID = "6d241a01-34c0-4c88-a8ff-8470d6cc16d4"
def run(_context: str):
    app = adsk.core.Application.get()
    hit = None
    for i in range(app.documents.count):
        d = app.documents.item(i)
        des = adsk.fusion.Design.cast(d.products.itemByProductType("DesignProductType"))
        if des is not None and des.rootComponent.id == ROOT_ID:
            hit = d
    if hit is None:
        print("FH_RESULT " + json.dumps({"ok": False, "why": "no document with that root id"}))
        return
    hit.activate()
    adsk.doEvents()
    act = adsk.fusion.Design.cast(app.activeProduct)
    print("FH_RESULT " + json.dumps({"ok": act.rootComponent.id == ROOT_ID, "docs": app.documents.count,
                                     "active_bodies": act.rootComponent.bRepBodies.count}))
