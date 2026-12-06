# Standing letter H (letter_h)

A desk present for a developer promoted from grade I to grade H. She writes
Java and .NET and works in Claude Code.

A slab-serif "I" turned a quarter turn is an "H". Stood on its two legs the
block reads **H**; laid on one leg it reads **I**. The lettering follows the
same idea: on its side the top serif reads `char grade = 'I';`, and stood up
the crossbar reads `grade--;`, which is what turns an `'I'` into an `'H'` in
both Java and C#. The back is engraved with `promote: I -> H` and a commit
trailer.

![What the script builds: both faces, both poses](letter_h_preview.png)

76 x 100 x 30 mm. One body plus 25 colour bodies (three lettering colours),
116 cm3 in all.

## How the pieces fit

```
design page  ->  spec.json  ->  make_letter_h.py  ->  letter_h_author.py  ->  Fusion
(design/)        (the choice)   (+ glyphs.json,       (generated)
                                  letter_h_part.py)
```

| File | What |
|---|---|
| `design/` | The design page (published as an artifact: <https://claude.ai/artifact/9SGYbq2C9NLGNNjfyQaszq>). Four directions, editable words, colours and size, a 3D view in both poses. `core.js` does the layout and writes the spec; it runs in the page and in node. |
| `spec.json` | One design: parameters, outline, every glyph's position, colours. Written by the page ("Copy spec" or "Save for Claude") or by `tools/default_spec.js`. |
| `glyphs.json` | Outlines of JetBrains Mono ExtraBold (SIL OFL 1.1), from `tools/extract_glyphs.py`. |
| `make_letter_h.py` | Turns a spec into the data tables of the Fusion script: glyph polygons grouped into sketches, closed-form expectations. |
| `letter_h_part.py` | The hand-written build logic, the same for every design. Edit this, not the generated file. |
| `letter_h_author.py` | **Generated** authoring script for the current `spec.json`. |
| `letter_h_author.bundled.py` | Bundled artifact sent to Fusion. Not committed. |
| `tools/dry_run.py`, `tools/fake_fusion.py` | Runs the authoring script without Fusion (see Status). Draws `letter_h_preview.png`. |

## Change the design

1. Open the design page, pick a direction, edit the words, colours and size.
2. Press **Copy spec** and paste over `spec.json` (or **Save for Claude** and
   ask Claude to pull it into the repo).
3. Regenerate and check:

```
cd artifacts/letter-h
python make_letter_h.py                                     # spec.json -> letter_h_author.py
python tools/dry_run.py --spec spec.json --png letter_h_preview.png   # needs shapely, matplotlib
```

## Build in Fusion

```
python -m fusionhelper.bundle artifacts/letter-h/letter_h_author.py
python -m fusionhelper.preflight artifacts/letter-h/letter_h_author.bundled.py   # must exit 0
python artifacts/biscuits/run_fusion.py artifacts/letter-h/letter_h_author.bundled.py   # EMPTY document
```

The script stops with a named error if any step is off: profile counts per
sketch, a closed-form volume after the block, the fillet, the chamfer and
the lettering, the area of the face after every lettering step (a pocket
that opened on the wrong side would pass a volume check and fail this one),
the number of colour bodies, the bounding box.

## Parameters

| Name | Value | |
|---|---|---|
| `letter_h` | 100 mm | height standing as H |
| `letter_w` | 76 mm | width as H (height as I) |
| `leg_w` | 16 mm | leg width |
| `bar_t` | 16 mm | crossbar thickness |
| `depth` | 30 mm | front to back; sets tip resistance |
| `corner_r` | 2 mm | round on the through-thickness edges |
| `edge_ch` | 1 mm | chamfer round both faces |
| `inlay_d` | 0.6 mm | depth of the colour inlay on the front |
| `deboss_d` | 0.6 mm | depth of the engraving on the back |

The blank is parametric. The lettering is fixed art laid out for these
values: small changes regenerate cleanly, but to resize the letter or change
the words, change the spec and regenerate so the lettering is laid out again.
The brace-legged direction has a fixed outline; only `depth` and `edge_ch`
stay live there.

## Stability

Lean needed to topple: as H 15.6 deg front/back, 35.8 deg sideways; as I
20.2 deg front/back, 51.6 deg sideways. Front/back as an H is the weak
direction, and `depth` is what buys more.

## Print

On its back, as modelled, no supports. Front face up: the three lettering
colours only appear in the top 0.6 mm (three layers at 0.2 mm), so colour
changes are confined to the last layers. The back engraving lands on the
bed face, where its 0.96 mm strokes are the feature most likely to fill in;
print the crossbar region alone first if that matters. Thinnest front stroke
1.26 mm, about three 0.4 mm lines.

## Status (2026-12-06)

Written in a cloud session with no Fusion and no Autodesk stubs.

- **Not yet run in Fusion.** No `FH_VERDICT1` exists for this part.
- **Preflight not yet passed against the locked stubs.** Against the old
  PyPI `adsk` 2.0.12157 stubs the lint rules raise nothing and pyright
  reports two findings, both inside the build kit and both from the age of
  those stubs (`constructionPlanes.createInput`, `setSymmetricExtent`).
- **Dry run passes** for this design and for the other three directions, an
  engraved front, and a set of glyphs with nested outlines. The authoring
  script runs unmodified against `tools/fake_fusion.py`, a stand-in that
  evaluates every expression, turns each sketch into regions and applies
  each cut and join to a simple solid model. That proves the script's
  bookkeeping: expressions, profile counts, which body each feature touches,
  the closed forms, mirrored lettering on the back. It proves nothing about
  Fusion itself: whether the fillet and chamfer solve, extrude directions on
  the real planes, timeline health, the verification stub.
