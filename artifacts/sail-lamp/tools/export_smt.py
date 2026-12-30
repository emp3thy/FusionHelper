"""Write one part's solid bodies to an SMT file, for the whole-lamp build.

    python artifacts/sail-lamp/tools/export_smt.py <hull|deck|boom|frame|hat> <out.smt>

Reads the bodies from the part's own open document: the LAST one Fusion lists
whose root bodies have exactly that part's names, so a rebuilt part is taken
before the one it replaced. The document need not be the active one, and
nothing in it is changed. Prints how many matched and which was taken; fails
when none does. A session utility, so it carries no verification stub.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[2] / "tests" / "integration"))
import lamp_geom  # noqa: E402
import sail_geom  # noqa: E402
from mcp_client import McpClient, parse_fh_result  # noqa: E402

EXPORT = '''
import adsk.core, adsk.fusion, json
WANT, OUT = %r, r"%s"
def run(_context: str):
    app = adsk.core.Application.get()
    found = []
    for at, doc in enumerate(app.documents, start=1):
        des = adsk.fusion.Design.cast(doc.products.itemByProductType("DesignProductType"))
        if des and sorted(b.name for b in des.rootComponent.bRepBodies) == WANT:
            found.append((at, des))
    if not found:
        print("FH_RESULT " + json.dumps({"ok": False, "open": app.documents.count}))
        return
    at, des = found[-1]
    solids = [b for b in des.rootComponent.bRepBodies]
    ok = adsk.fusion.TemporaryBRepManager.get().exportToFile(solids, OUT)
    print("FH_RESULT " + json.dumps({
        "ok": bool(ok), "matching": [n for n, _des in found], "taken": at, "bodies": len(solids),
        "volume_mm3": round(sum(b.volume for b in solids) * 1000, 1)}))
'''


def names(part):
    """The names of the part's root bodies, sorted."""
    return sorted(row[1] for row in lamp_geom.bodies(sail_geom.load_spec()) if row[0] == part)


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in lamp_geom.PARTS or not sys.argv[2].endswith(".smt"):
        raise SystemExit(__doc__)
    part, out = sys.argv[1], Path(sys.argv[2]).resolve()
    if '"' in str(out):
        raise SystemExit("output path must not contain quotes")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)              # so an export that writes nothing is seen
    c = McpClient("http://127.0.0.1:27182/mcp")
    c.initialize()
    r = c.execute(EXPORT % (names(part), out))
    if not r.success:
        raise SystemExit(r.error[-1500:])
    result = parse_fh_result(r.message)
    print("%s: %s" % (part, json.dumps(result)))
    if "taken" not in result:
        raise SystemExit("%s: no open document holds exactly the bodies %s" % (part, ", ".join(names(part))))
    if not result["ok"] or not out.exists() or not out.stat().st_size:
        raise SystemExit("%s: Fusion did not write %s" % (part, out.name))
    print("%s: %d documents match, took number %d; %s is %d bytes"
          % (part, len(result["matching"]), result["taken"], out.name, out.stat().st_size))


if __name__ == "__main__":
    main()
