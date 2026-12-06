"""Small Fusion session controls for the biscuit builds (no stub: these
are session utilities, not part builds).
  python ctl.py probe | undo | newdoc | paint | shot <out.png>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests" / "integration"))
from mcp_client import McpClient  # noqa: E402

PROBE = '''
import adsk.core, adsk.fusion, json
def run(_context: str):
    app = adsk.core.Application.get()
    doc = app.activeDocument
    des = adsk.fusion.Design.cast(app.activeProduct)
    root = des.rootComponent
    print("FH_RESULT " + json.dumps({
        "name": doc.name, "isSaved": doc.isSaved,
        "bodies": [b.name for b in root.bRepBodies],
        "sketches": root.sketches.count, "timeline": des.timeline.count,
        "params": des.userParameters.count, "docs": app.documents.count}))
'''

NEWDOC = '''
import adsk.core, adsk.fusion
def run(_context: str):
    app = adsk.core.Application.get()
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    des = adsk.fusion.Design.cast(app.activeProduct)
    des.designType = adsk.fusion.DesignTypes.ParametricDesignType
    print("FH_RESULT new doc", doc.name, "bodies", des.rootComponent.bRepBodies.count)
'''

DOCS = '''
import adsk.core, adsk.fusion, json
def run(_context: str):
    app = adsk.core.Application.get()
    out = []
    for i in range(app.documents.count):
        d = app.documents.item(i)
        des = adsk.fusion.Design.cast(d.products.itemByProductType("DesignProductType"))
        out.append([d.name, d.isSaved, des.rootComponent.bRepBodies.count if des else -1])
    print("FH_RESULT " + json.dumps(out))
'''

CLOSE_UNSAVED = '''
import adsk.core, adsk.fusion
def run(_context: str):
    app = adsk.core.Application.get()
    victims = []
    for i in range(app.documents.count):
        d = app.documents.item(i)
        if not d.isSaved and d.name.startswith("Untitled"):
            victims.append(d)
    n = 0
    for d in victims:
        adsk.doEvents()
        d.close(False)
        n += 1
    print("FH_RESULT closed", n, "remaining", app.documents.count)
'''

GROUP = '''
import adsk.core, adsk.fusion, json
def run(_context: str):
    app = adsk.core.Application.get()
    docs = [app.documents.item(i) for i in range(app.documents.count)]
    last = app.activeDocument
    report = []
    touched = False
    for d in docs:
        # Look BEFORE activating: Fusion is shared with other sessions,
        # and a document that is not ours must never be switched to.
        peek = adsk.fusion.Design.cast(d.products.itemByProductType("DesignProductType"))
        if peek is None or not any(x.name.startswith("foot_")
                                   for x in peek.rootComponent.bRepBodies):
            report.append([d.name, "skipped: no loose feet at root (not activated)"])
            continue
        d.activate()
        touched = True
        adsk.doEvents()
        des = adsk.fusion.Design.cast(app.activeProduct)
        root = des.rootComponent
        bodies = [b for b in root.bRepBodies]      # list first: moves mutate the collection
        names = sorted(b.name for b in bodies)
        kind = ("Christmas tree" if any(n.startswith("tree") for n in names) else
                "Chocolate sandwich" if any(n.startswith("choc") for n in names) else
                "Pink wafer" if any(n.startswith("wafer") for n in names) else
                "Custard cream" if "cream" in names else "Jam biscuit")
        v0 = sum(b.volume for b in bodies)
        # New documents can come up as "Part" designs, which refuse a second
        # component; "Hybrid" allows bodies and components together.
        if des.designIntent == adsk.fusion.DesignIntentTypes.PartDesignIntentType:
            des.designIntent = adsk.fusion.DesignIntentTypes.HybridDesignIntentType
        occ_c = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
        occ_c.component.name = kind
        occ_f = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
        occ_f.component.name = "Feet"
        for b in bodies:
            adsk.doEvents()
            b.moveToComponent(occ_f if b.name.startswith("foot_") else occ_c)
        cb = [b for b in occ_c.component.bRepBodies]
        fb = [b for b in occ_f.component.bRepBodies]
        v1 = sum(b.volume for b in cb) + sum(b.volume for b in fb)
        same = sorted(b.name for b in cb + fb) == names
        occ_c.isLightBulbOn = True
        occ_f.isLightBulbOn = True
        report.append([d.name, kind, len(cb), "Feet", len(fb),
                       "left at root", root.bRepBodies.count,
                       "names kept", same, "dvol_mm3", round((v1 - v0) * 1000, 4)])
    if touched:
        last.activate()
    print("FH_RESULT " + json.dumps(report))
'''

SETPARAM = '''
import adsk.core, adsk.fusion, json
NAME, EXPR, ONLY = "%s", "%s", "%s"
def run(_context: str):
    # Edit one user parameter in EVERY open biscuit document, then report
    # timeline health and the bounding size of the feet.
    app = adsk.core.Application.get()
    docs = [app.documents.item(i) for i in range(app.documents.count)]
    last = app.activeDocument
    report = []
    touched = False
    for d in docs:
        peek = adsk.fusion.Design.cast(d.products.itemByProductType("DesignProductType"))
        if peek is None or peek.userParameters.itemByName(NAME) is None:
            report.append([d.name, "no such parameter (not activated)"])
            continue
        if ONLY:
            # restrict to documents holding a body whose name starts with
            # ONLY (e.g. "wafer"), looked up without activating anything
            names = [b.name for b in peek.rootComponent.bRepBodies]
            for o in peek.rootComponent.occurrences:
                names += [b.name for b in o.component.bRepBodies]
            if not any(n.startswith(ONLY) for n in names):
                report.append([d.name, "not a %s document (not activated)" % ONLY])
                continue
        d.activate()
        touched = True
        adsk.doEvents()
        des = adsk.fusion.Design.cast(app.activeProduct)
        prm = des.userParameters.itemByName(NAME)
        old = prm.expression
        prm.expression = EXPR
        adsk.doEvents()
        tl = des.timeline
        bad = [tl.item(i).name for i in range(tl.count) if tl.item(i).healthState != 0]
        kinds = []
        for o in des.rootComponent.occurrences:
            kinds.append(o.component.name)
        report.append([kinds, old, "->", prm.expression, "unhealthy", bad])
    if touched:
        last.activate()
    print("FH_RESULT " + json.dumps(report))
'''

GROUP1 = '''
import adsk.core, adsk.fusion, json
NAME = "%s"
def run(_context: str):
    # Move every root body of the ACTIVE document into one component.
    app = adsk.core.Application.get()
    des = adsk.fusion.Design.cast(app.activeProduct)
    root = des.rootComponent
    bodies = [b for b in root.bRepBodies]      # list first: moves mutate the collection
    names = sorted(b.name for b in bodies)
    if not bodies:
        print("FH_RESULT " + json.dumps({"ok": False, "why": "no bodies at root"}))
        return
    if not all(n.startswith("foot_") for n in names):
        print("FH_RESULT " + json.dumps({"ok": False, "why": "not the feet-only document", "names": names[:4]}))
        return
    v0 = sum(b.volume for b in bodies)
    if des.designIntent == adsk.fusion.DesignIntentTypes.PartDesignIntentType:
        des.designIntent = adsk.fusion.DesignIntentTypes.HybridDesignIntentType
    occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    occ.component.name = NAME
    for b in bodies:
        adsk.doEvents()
        b.moveToComponent(occ)
    moved = [b for b in occ.component.bRepBodies]
    occ.isLightBulbOn = True
    tl = des.timeline
    bad = [tl.item(i).name for i in range(tl.count) if tl.item(i).healthState != 0]
    print("FH_RESULT " + json.dumps({
        "ok": True, "component": NAME, "bodies": len(moved), "left_at_root": root.bRepBodies.count,
        "names_kept": sorted(b.name for b in moved) == names,
        "dvol_mm3": round((sum(b.volume for b in moved) - v0) * 1000, 4), "unhealthy": bad}))
'''

PAINT = '''
import adsk.core, adsk.fusion
COLOURS = {
    "biscuit": (222, 190, 130), "foot_disc": (222, 190, 130),
    "thigh": (205, 170, 115), "shin": (205, 170, 115),
    "leg": (205, 170, 115), "jam": (214, 60, 80), "wafer": (242, 172, 160),
    "ink": (25, 22, 22), "cheek": (236, 120, 150), "cream": (250, 246, 236),
    "foot_cream": (250, 246, 236), "scroll": (92, 52, 30),
    "wafer_cream": (250, 246, 236),
    "print_brace": (120, 125, 135),
    "choc": (52, 36, 30), "filling": (250, 246, 236),
    "tree": (30, 120, 60), "tinsel": (205, 30, 45), "light": (250, 212, 50),
    "bauble_red": (205, 30, 45), "bauble_silver": (192, 196, 202),
    "star": (250, 200, 40), "trunk": (112, 72, 42),
    "foot_box": (205, 30, 45), "foot_ribbon": (192, 196, 202),
    "foot_bow": (192, 196, 202),
}
WAFER_LEGS = (250, 246, 236)   # the pink wafer has white legs
def run(_context: str):
    app = adsk.core.Application.get()
    des = adsk.fusion.Design.cast(app.activeProduct)
    root = des.rootComponent
    base = None
    libs = app.materialLibraries
    for i in range(libs.count):
        lib = libs.item(i)
        if "ppearance" not in lib.name:
            continue
        aps = lib.appearances
        for j in range(aps.count):
            cand = aps.item(j)
            if cand.name.startswith("Plastic - Matte"):
                base = cand
                break
        if base:
            break
    if base is None:
        print("FH_RESULT no base appearance found; nothing painted")
        return
    done = 0
    # bodies at root AND inside components (after `group`)
    todo = [b for b in root.bRepBodies]
    for o in root.occurrences:
        todo += [b for b in o.component.bRepBodies]
    is_wafer = any(b.name.startswith("wafer") for b in todo)
    is_choc = any(b.name.startswith("choc") for b in todo)
    is_jam = any(b.name == "jam" for b in todo)
    is_tree = any(b.name.startswith("tree") for b in todo)
    for b in todo:
        adsk.doEvents()
        key = None
        for k in sorted(COLOURS, key=len, reverse=True):
            if b.name.startswith(k):
                key = k
                break
        if key is None:
            continue
        nm = "fh_" + key
        rgb = COLOURS[key]
        if is_wafer and key in ("thigh", "shin", "leg"):
            nm = "fh_white_leg"
            rgb = WAFER_LEGS
        if is_wafer and key == "foot_disc":
            nm = "fh_wafer"              # pink feet; the cream tops stay
            rgb = COLOURS["wafer"]       # white, as socks
        if key == "print_brace":
            # scaffold bands take the colour of the filament already in
            # use at that height
            if b.name.startswith("print_brace_fill"):
                which = "jam" if is_jam else "filling" if is_choc else "cream"
            else:
                which = "choc" if is_choc else "wafer" if is_wafer else "biscuit"
            nm = "fh_" + which
            rgb = COLOURS[which]
        if key in ("foot_ribbon", "foot_bow"):
            # present 1 (+X): silver ribbon; present 2 (-X): green ribbon
            if b.name.split("_")[2] == "2":
                nm = "fh_ribbon_green"
                rgb = (40, 150, 75)
            else:
                nm = "fh_ribbon_silver"
                rgb = (192, 196, 202)
        if is_tree and key in ("leg", "foot_disc"):
            nm = "fh_trunk"              # brown legs and boots on the tree
            rgb = COLOURS["trunk"]
        if is_jam and key == "foot_cream":
            nm = "fh_jam"                # jam socks on the jam biscuit
            rgb = COLOURS["jam"]
        if is_choc and key in ("leg", "foot_disc"):
            nm = "fh_choc"
            rgb = COLOURS["choc"]
        if is_choc and key == "ink":
            nm = "fh_white_ink"          # light face on a dark cookie
            rgb = COLOURS["filling"]
        ap = None
        for j in range(des.appearances.count):
            if des.appearances.item(j).name == nm:
                ap = des.appearances.item(j)
        if ap is None:
            ap = des.appearances.addByCopy(base, nm)
            prop = adsk.core.ColorProperty.cast(
                ap.appearanceProperties.itemByName("Color"))
            r, g, bl = rgb
            prop.value = adsk.core.Color.create(r, g, bl, 255)
        b.appearance = ap
        done += 1
    print("FH_RESULT painted", done, "of", len(todo))
'''

SHOT = '''
import adsk.core, adsk.fusion
def run(_context: str):
    app = adsk.core.Application.get()
    des = adsk.fusion.Design.cast(app.activeProduct)
    for sk in des.rootComponent.sketches:
        sk.isLightBulbOn = False
    for pl in des.rootComponent.constructionPlanes:
        pl.isLightBulbOn = False
    vp = app.activeViewport
    cam = vp.camera
    cam.target = adsk.core.Point3D.create(0, -1, 0)
    cam.eye = adsk.core.Point3D.create(%s)
    cam.upVector = adsk.core.Vector3D.create(0, 1, 0)
    cam.isFitView = True
    cam.isSmoothTransition = False
    vp.camera = cam
    adsk.doEvents()
    vp.fit()
    adsk.doEvents()
    ok = vp.saveAsImageFile(r"%s", 1400, 1000)
    print("FH_RESULT shot", ok)
'''

ACTIVATE = '''
import adsk.core, adsk.fusion, json
KIND = "%s"
def run(_context: str):
    # Find the document by CONTENT, never by position: the user closes
    # and reorders documents while we work.
    app = adsk.core.Application.get()
    hits = []
    for i in range(app.documents.count):
        d = app.documents.item(i)
        des = adsk.fusion.Design.cast(d.products.itemByProductType("DesignProductType"))
        if des is None:
            continue
        root = des.rootComponent
        names = [b.name for b in root.bRepBodies]
        for o in root.occurrences:
            names += [b.name for b in o.component.bRepBodies]
        kind = ("tree" if any(n.startswith("tree") for n in names) else
                "wafer" if any(n.startswith("wafer") for n in names) else
                "choc" if any(n.startswith("choc") for n in names) else
                "custard" if "cream" in names else
                "jam" if "jam" in names else
                "empty" if not names else "other")
        if kind == KIND:
            hits.append(d)
    # empty documents are interchangeable: any one will do
    if len(hits) != 1 and not (KIND == "empty" and hits):
        print("FH_RESULT " + json.dumps({"ok": False, "kind": KIND, "matches": len(hits)}))
        return
    hits[0].activate()
    adsk.doEvents()
    print("FH_RESULT " + json.dumps({"ok": True, "kind": KIND, "active": app.activeDocument.name}))
'''

cmd = sys.argv[1]
c = McpClient("http://127.0.0.1:27182/mcp")
c.initialize()
if cmd == "undo":
    print(c.undo())
elif cmd == "undoall":
    n = 0
    while n < 40:
        out = c.undo()
        text = out["result"]["content"][0]["text"]
        n += 1
        if '"canUndo": false' in text or '"success": false' in text:
            break
    print("undid", n, "steps;", " ".join(text.split())[:160])
elif cmd == "setparam":
    only = sys.argv[4] if len(sys.argv) > 4 else ""
    r = c.execute(SETPARAM % (sys.argv[2], sys.argv[3], only))
    print("SUCCESS", r.success, (r.message if r.success else r.error)[-600:])
elif cmd == "group1":
    r = c.execute(GROUP1 % sys.argv[2])
    print("SUCCESS", r.success, (r.message if r.success else r.error)[-500:])
elif cmd == "activate":
    r = c.execute(ACTIVATE % sys.argv[2])
    print("SUCCESS", r.success, (r.message if r.success else r.error)[-300:])
else:
    if cmd == "shot":
        out = str(Path(sys.argv[2]).resolve())
        view = sys.argv[3] if len(sys.argv) > 3 else "6, -14, 28"
        text = SHOT % (view, out)
    else:
        text = {"probe": PROBE, "newdoc": NEWDOC, "paint": PAINT, "docs": DOCS, "group": GROUP, "close_unsaved": CLOSE_UNSAVED}[cmd]
    r = c.execute(text)
    print("SUCCESS", r.success)
    print((r.message if r.success else r.error)[-1500:])
