"""Export bodies of the active Fusion design as STL files, then read each
file back and print its size so the units can be checked.

    python artifacts/gear-art/fusion_export.py <out_dir> [name_prefix ...]

A session utility, not a part build, so it carries no verify stub. It
talks to the open Fusion over its MCP port, through the client in
tests/integration (pass the repo checkout that has it as FH_REPO, or run
from a checkout where tests/integration exists). With no prefixes it
exports every body in the root component.
"""
import json
import os
import struct
import sys
from pathlib import Path

repo = Path(os.environ.get("FH_REPO", Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(repo / "tests" / "integration"))
from mcp_client import McpClient  # noqa: E402

SCRIPT = '''
import json
import os

import adsk.core
import adsk.fusion


def run(_context: str):
    app = adsk.core.Application.get()
    des = adsk.fusion.Design.cast(app.activeProduct)
    out_dir = %r
    prefixes = %r
    done = []
    for b in des.rootComponent.bRepBodies:
        adsk.doEvents()
        if prefixes and not b.name.startswith(tuple(prefixes)):
            continue
        path = os.path.join(out_dir, b.name + ".stl")
        opts = des.exportManager.createSTLExportOptions(b, path)
        opts.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        opts.sendToPrintUtility = False
        des.exportManager.execute(opts)
        done.append(b.name)
    print("FH_RESULT " + json.dumps(done))
'''


def stl_size(path):
    """(x, y, z) extent of a binary STL, in the file's own units."""
    raw = path.read_bytes()
    n = struct.unpack_from("<I", raw, 80)[0]
    lo, hi = [1e30] * 3, [-1e30] * 3
    for i in range(n):
        vs = struct.unpack_from("<9f", raw, 84 + 50 * i + 12)
        for k in range(9):
            lo[k % 3] = min(lo[k % 3], vs[k])
            hi[k % 3] = max(hi[k % 3], vs[k])
    return n, [hi[k] - lo[k] for k in range(3)]


def main(argv):
    out_dir = Path(argv[1]).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    c = McpClient("http://127.0.0.1:27182/mcp")
    c.initialize()
    r = c.execute(SCRIPT % (str(out_dir), list(argv[2:])))
    if not r.success:
        print(r.error[-1500:])
        return 1
    names = []
    for line in r.message.splitlines():
        if line.startswith("FH_RESULT "):
            names = json.loads(line[len("FH_RESULT "):])
    for nm in names:
        n, size = stl_size(out_dir / (nm + ".stl"))
        print("%-14s %7d triangles  %.2f x %.2f x %.2f"
              % (nm, n, size[0], size[1], size[2]))
    print("exported %d bodies to %s" % (len(names), out_dir))
    return 0 if names else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
