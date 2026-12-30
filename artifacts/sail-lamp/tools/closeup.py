"""Take a close-up of the active document, for a detail the whole views miss.

    python artifacts/sail-lamp/tools/closeup.py <out.png> tx ty tz dx dy dz extent

The camera looks at the target (tx, ty, tz, in mm) from the direction
(dx, dy, dz), with Z up and no perspective; `extent` is the height of the
view in mm. It moves the camera and saves the image, and changes
nothing else: sketches and planes stay as they are. The README gives the
numbers for each close-up in out/. A session utility, so it carries no
verification stub.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tests" / "integration"))
from mcp_client import McpClient  # noqa: E402

CLOSEUP = '''
import adsk.core, adsk.fusion
T, D, EXT, OUT = %r, %r, %r, r"%s"
def run(_context: str):
    app = adsk.core.Application.get()
    vp = app.activeViewport
    cam = vp.camera
    cam.isSmoothTransition = False
    cam.cameraType = adsk.core.CameraTypes.OrthographicCameraType
    cam.target = adsk.core.Point3D.create(*[0.1 * v for v in T])
    cam.eye = adsk.core.Point3D.create(*[0.1 * t + 60 * d for t, d in zip(T, D)])
    cam.upVector = adsk.core.Vector3D.create(0, 0, 1)
    cam.viewExtents = 0.1 * EXT
    vp.camera = cam
    adsk.doEvents()
    print("FH_RESULT shot", app.activeDocument.name, vp.saveAsImageFile(OUT, 1600, 1200))
'''


def main():
    if len(sys.argv) != 9 or not sys.argv[1].endswith(".png"):
        raise SystemExit(__doc__)
    out = Path(sys.argv[1]).resolve()
    if '"' in str(out):
        raise SystemExit("output path must not contain quotes")
    n = [float(v) for v in sys.argv[2:9]]
    out.parent.mkdir(parents=True, exist_ok=True)
    c = McpClient("http://127.0.0.1:27182/mcp")
    c.initialize()
    r = c.execute(CLOSEUP % (n[0:3], n[3:6], n[6], out))
    print("SUCCESS", r.success)
    print((r.message if r.success else r.error)[-1500:])
    return 0 if r.success else 1


if __name__ == "__main__":
    sys.exit(main())
