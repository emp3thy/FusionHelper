"""Export the built letter as ONE 3MF file holding every body.

    python artifacts/letter-h/tools/export_3mf.py [out.3mf]

Run after letter_h_author.bundled.py has built in the ACTIVE Fusion document.
Default output: letter_h.3mf beside the author script. A session utility
like artifacts/biscuits/ctl.py, not a part build, so no verification stub.

Why the whole root component and not a sub-component: Fusion creates a
"Part" document by default, and a Part document can hold only one component
(the root). Moving the bodies into a new component fails there with "Part
Design documents can only contain one component". The root already is that
one component, so it is exported as a unit.

Why the bodies are not joined: the lettering is flush with the face, so
joining it into the H leaves a plain H, and the letters do not touch each
other, so they cannot become one body. The slicer loads the file as one
object with parts and the colour is assigned per part.

After the export the file is opened and checked: one mesh object per body,
and the meshes' total volume against the bodies' total volume.
"""
import json
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tests" / "integration"))
from mcp_client import McpClient  # noqa: E402

EXPORT = '''
import adsk.core, adsk.fusion, json
OUT = r"%s"
def run(_context: str):
    app = adsk.core.Application.get()
    des = adsk.fusion.Design.cast(app.activeProduct)
    root = des.rootComponent
    names = [b.name for b in root.bRepBodies]
    if "letter_h" not in names:
        print("FH_RESULT " + json.dumps({"ok": False, "why": "no letter_h body at root",
                                         "doc": app.activeDocument.name, "names": names[:4]}))
        return
    opts = des.exportManager.createC3MFExportOptions(root, OUT)
    opts.isOneFilePerBody = False
    opts.sendToPrintUtility = False
    opts.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
    ok = des.exportManager.execute(opts)
    print("FH_RESULT " + json.dumps({
        "ok": bool(ok), "doc": app.activeDocument.name, "bodies": names,
        "volume_mm3": round(sum(b.volume for b in root.bRepBodies) * 1000, 2)}))
'''


def mesh_volumes(path):
    """Volume (model units cubed) of every mesh object in a 3MF."""
    out = []
    with zipfile.ZipFile(path) as z:
        models = [n for n in z.namelist() if n.endswith(".model")]
        for name in models:
            xml = z.read(name).decode("utf-8")
            for mesh in re.findall(r"<mesh>(.*?)</mesh>", xml, flags=re.S):
                verts = [tuple(float(v) for v in m) for m in re.findall(
                    r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', mesh)]
                vol = 0.0
                for a, b, c in re.findall(
                        r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', mesh):
                    p, q, r = verts[int(a)], verts[int(b)], verts[int(c)]
                    vol += (p[0] * (q[1] * r[2] - q[2] * r[1])
                            - p[1] * (q[0] * r[2] - q[2] * r[0])
                            + p[2] * (q[0] * r[1] - q[1] * r[0])) / 6.0
                out.append(abs(vol))
    return out


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "letter_h.3mf"
    out = out.resolve()
    if '"' in str(out):
        raise SystemExit("output path must not contain quotes")
    c = McpClient("http://127.0.0.1:27182/mcp")
    c.initialize()
    r = c.execute(EXPORT % out)
    text = r.message if r.success else r.error
    print("SUCCESS", r.success)
    print(text[-1500:])
    if not r.success:
        raise SystemExit(1)
    line = [ln for ln in text.splitlines() if ln.startswith("FH_RESULT ")][-1]
    result = json.loads(line[len("FH_RESULT "):])
    if not result["ok"]:
        raise SystemExit(1)
    vols = mesh_volumes(out)
    total, want = sum(vols), result["volume_mm3"]
    print("3MF %s: %d bytes, %d mesh objects for %d bodies, %.1f mm3 (bodies %.1f)"
          % (out.name, out.stat().st_size, len(vols), len(result["bodies"]), total, want))
    if len(vols) != len(result["bodies"]):
        raise SystemExit("object count does not match the body count")
    if abs(total - want) > 0.005 * want:
        raise SystemExit("mesh volume is more than 0.5 % from the bodies")
    print("export: PASS")


if __name__ == "__main__":
    main()
