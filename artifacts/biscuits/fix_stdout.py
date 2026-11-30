"""Environment repair for the Fusion MCP add-in (not a part build).

The add-in wraps sys.stdout in a `_NsSanitizedWriter` on every execute and
does not unwrap it. After a few hundred calls each write recurses through
every layer, hits Python's recursion limit, and script output is silently
lost: executes return success with an EMPTY message (measured 2026-11-30 at
389 layers). This walks the `_original` chain back to the base stream and
reinstates it, for stdout and stderr. Result is written to a file because
print does not work until it has run."""
import sys, json


def _unwind(stream):
    depth = 0
    seen = set()
    while id(stream) not in seen and depth < 100000:
        seen.add(id(stream))
        try:
            inner = object.__getattribute__(stream, "__dict__").get("_original")
        except Exception:
            inner = None
        if inner is None:
            break
        stream = inner
        depth += 1
    return stream, depth


def run(_context: str):
    out, d_out = _unwind(sys.stdout)
    err, d_err = _unwind(sys.stderr)
    sys.stdout = out
    sys.stderr = err
    with open(r"C:\Users\gethi\sources\FusionHelper\artifacts\biscuits\fix_stdout_result.json",
              "w", encoding="utf-8") as f:
        json.dump({"stdout_layers_removed": d_out, "stderr_layers_removed": d_err,
                   "stdout_now": type(out).__name__, "stderr_now": type(err).__name__}, f)
    print("FH_RESULT stdout unwound", d_out, "stderr", d_err)
