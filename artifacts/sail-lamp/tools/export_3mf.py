"""Export the part in the ACTIVE Fusion document as one 3MF and check it.

    python artifacts/sail-lamp/tools/export_3mf.py <out.3mf>

Run after a sail lamp authoring script has built in the active document. A
session utility, not a part build, so it carries no verification stub.

The root component is exported whole: Fusion's default "Part" document can
hold only that one component. After the export the file is opened and
checked: one mesh object per body, and the meshes' total volume within
0.5 % of the bodies' volume.

A hat cut into its colours (bodies named band_NN and sail_NN) is then
rewritten as two parts, <name>_clear and <name>_black, so the slicer takes
one filament for each; see threemf.py.
"""
import json
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tests" / "integration"))
from mcp_client import McpClient  # noqa: E402
import threemf  # noqa: E402

EXPORT = '''
import adsk.core, adsk.fusion, json
OUT = r"%s"
def run(_context: str):
    app = adsk.core.Application.get()
    des = adsk.fusion.Design.cast(app.activeProduct)
    root = des.rootComponent
    names = [b.name for b in root.bRepBodies]
    if not names:
        print("FH_RESULT " + json.dumps({"ok": False, "why": "no bodies at root",
                                         "doc": app.activeDocument.name}))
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
        for name in [n for n in z.namelist() if n.endswith(".model")]:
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
    out = Path(sys.argv[1]).resolve()
    if '"' in str(out):
        raise SystemExit("output path must not contain quotes")
    out.parent.mkdir(parents=True, exist_ok=True)
    c = McpClient("http://127.0.0.1:27182/mcp")
    c.initialize()
    r = c.execute(EXPORT % out)
    text = r.message if r.success else r.error
    print("SUCCESS", r.success)
    if not r.success:
        print(text[-1500:])
        raise SystemExit(1)
    line = [ln for ln in text.splitlines() if ln.startswith("FH_RESULT ")][-1]
    result = json.loads(line[len("FH_RESULT "):])
    print(line[:400])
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
    if any(n.startswith("band_") for n in result["bodies"]):
        parts = threemf.regroup(out, out, out.stem)
        for part, vol in parts.items():
            print("part %s: %.1f mm3" % (part, vol))
        if abs(sum(parts.values()) - want) > 0.005 * want:
            raise SystemExit("the two parts' volume is more than 0.5 % from the bodies")
    print("export: PASS")


if __name__ == "__main__":
    main()
