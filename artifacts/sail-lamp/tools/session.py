"""Fusion session controls for the sail lamp builds. Session utilities, not
part builds, so they carry no verification stub.

    python tools/session.py probe
    python tools/session.py newdoc
    python tools/session.py run <bundled.py>        log saved beside it as .log; a script with an
                                                    SMT_DIR is told where out/ is
    python tools/session.py shot <out.png> <front|back|stern|bow|top|below|iso>
    python tools/session.py docs                    every open document and what it holds
    python tools/session.py close <body> <mm3>      close never-saved documents holding only
                                                    that body at that volume (a superseded build)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tests" / "integration"))
from mcp_client import McpClient  # noqa: E402

URL = "http://127.0.0.1:27182/mcp"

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
CLOSE = %r
def run(_context: str):
    app = adsk.core.Application.get()
    rows, doomed = [], []
    for doc in app.documents:
        des = adsk.fusion.Design.cast(doc.products.itemByProductType("DesignProductType"))
        bodies = [(b.name, round(b.volume * 1000, 1)) for b in des.rootComponent.bRepBodies] if des else None
        rows.append({"name": doc.name, "saved": doc.isSaved, "bodies": bodies})
        if (CLOSE and not doc.isSaved and bodies and len(bodies) == 1
                and bodies[0][0] == CLOSE[0] and abs(bodies[0][1] - CLOSE[1]) < 0.5):
            doomed.append(doc)
    for doc in doomed:
        doc.close(False)
        adsk.doEvents()
    print("FH_RESULT " + json.dumps({"closed": len(doomed), "open": app.documents.count, "docs": rows}))
'''

# eye direction (from the part's centre) and up vector, per view
VIEWS = {
    "front": ((0, -1, 0), (0, 0, 1)),
    "back": ((0, 1, 0), (0, 0, 1)),
    "stern": ((-1, 0, 0), (0, 0, 1)),        # from aft, for the hull (X runs stern to bow)
    "bow": ((1, 0, 0), (0, 0, 1)),           # from forward
    "top": ((0, 0, 1), (0, 1, 0)),
    "below": ((0.25, -0.45, -1), (0, 0, 1)),
    "iso": ((0.55, -1, 0.6), (0, 0, 1)),
}

SHOT = '''
import adsk.core, adsk.fusion
EYE, UP, OUT = %r, %r, r"%s"
def run(_context: str):
    app = adsk.core.Application.get()
    des = adsk.fusion.Design.cast(app.activeProduct)
    root = des.rootComponent
    for sk in root.sketches:
        sk.isLightBulbOn = False
    for pl in root.constructionPlanes:
        pl.isLightBulbOn = False
    bb = root.boundingBox
    cx = (bb.minPoint.x + bb.maxPoint.x) / 2
    cy = (bb.minPoint.y + bb.maxPoint.y) / 2
    cz = (bb.minPoint.z + bb.maxPoint.z) / 2
    reach = 3 * max(bb.maxPoint.x - bb.minPoint.x, bb.maxPoint.y - bb.minPoint.y,
                    bb.maxPoint.z - bb.minPoint.z)
    vp = app.activeViewport
    cam = vp.camera
    cam.target = adsk.core.Point3D.create(cx, cy, cz)
    cam.eye = adsk.core.Point3D.create(cx + EYE[0] * reach, cy + EYE[1] * reach, cz + EYE[2] * reach)
    cam.upVector = adsk.core.Vector3D.create(UP[0], UP[1], UP[2])
    cam.isFitView = True
    cam.isSmoothTransition = False
    vp.camera = cam
    adsk.doEvents()
    vp.fit()
    adsk.doEvents()
    ok = vp.saveAsImageFile(OUT, 1600, 1200)
    print("FH_RESULT shot", ok)
'''


def with_smt_dir(text, folder):
    """The script with the folder of its SMT files filled in, if it reads any:
    a path on this machine, so it goes into what is sent and not into a file."""
    return text.replace('\nSMT_DIR = ""', "\nSMT_DIR = %r" % folder.as_posix(), 1)


def main():
    cmd = sys.argv[1]
    c = McpClient(URL)
    c.initialize()
    if cmd == "run":
        path = Path(sys.argv[2])
        r = c.execute(with_smt_dir(path.read_text(encoding="utf-8"), path.resolve().parent / "out"))
        log = path.with_suffix(".log")
        log.write_text("SUCCESS=%s\n--- message ---\n%s\n--- error ---\n%s\n"
                       % (r.success, r.message, r.error), encoding="utf-8")
        print("SUCCESS", r.success)
        text = r.message if r.success else r.error
        for line in text.splitlines():
            if (line.startswith(("FH ", "FH_RESULT", "FH_VERDICT1", "FH_CHECK1"))
                    or "Error" in line or "error" in line[:40]):
                print(line[:600])
        print("log:", log)
        return 0 if r.success else 1
    if cmd == "shot":
        out = Path(sys.argv[2]).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        eye, up = VIEWS[sys.argv[3] if len(sys.argv) > 3 else "iso"]
        text = SHOT % (eye, up, out)
    elif cmd == "docs":
        text = DOCS % (None,)
    elif cmd == "close":
        text = DOCS % ((sys.argv[2], float(sys.argv[3])),)
    else:
        text = {"probe": PROBE, "newdoc": NEWDOC}[cmd]
    r = c.execute(text)
    print("SUCCESS", r.success)
    print((r.message if r.success else r.error)[-1500:])
    return 0 if r.success else 1


if __name__ == "__main__":
    sys.exit(main())
