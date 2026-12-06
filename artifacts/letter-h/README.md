# Standing letter H (letter_h)

A desk present for a developer promoted from grade I to grade H. She writes
Java and .NET and works in Claude Code.

A slab-serif "I" turned a quarter turn is an "H". Stood on its two legs the
block reads **H**; laid on one leg it reads **I**. One word is inlaid across
the crossbar, level when it stands as an H: `/promote`, set lowercase the
way a slash command is typed. Nothing on the back.

![Built in Fusion, lying on its back as it prints](letter_h_fusion.png)

![Offline dry run: both faces, both poses](letter_h_preview.png)

76 x 100 x 30 mm. One body plus 8 colour bodies (one per character, one
lettering colour), 116.5 cm3 in all.

## How the pieces fit

```
design page  ->  spec.json  ->  make_letter_h.py  ->  letter_h_author.py  ->  Fusion
(design/)        (the choice)   (+ glyphs.json,       (generated)
                                  letter_h_part.py)
```

| File | What |
|---|---|
| `design/` | The design page (published as an artifact: <https://claude.ai/artifact/9SGYbq2C9NLGNNjfyQaszq>). Three directions (`/promote` on the crossbar, `/promote` on a leg, and two lines of code), editable words, colours and size, a 3D view in both poses. `core.js` does the layout and writes the spec; it runs in the page and in node. |
| `spec.json` | One design: parameters, outline, every glyph's position, colours. Written by the page ("Copy spec" or "Save for Claude") or by `tools/default_spec.js`. |
| `glyphs.json` | Outlines of JetBrains Mono ExtraBold (SIL OFL 1.1), from `tools/extract_glyphs.py`. |
| `make_letter_h.py` | Turns a spec into the data tables of the Fusion script: glyph polygons grouped into sketches, closed-form expectations. |
| `letter_h_part.py` | The hand-written build logic, the same for every design. Edit this, not the generated file. |
| `letter_h_author.py` | **Generated** authoring script for the current `spec.json`. |
| `letter_h_author.bundled.py` | Bundled artifact sent to Fusion. Not committed. |
| `tools/export_3mf.py` | Exports the built letter from the active Fusion document as one 3MF and checks it. |
| `letter_h.3mf` | That export for the current design: 9 named mesh objects in one file. |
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

## Export for printing

```
python artifacts/letter-h/tools/export_3mf.py        # writes artifacts/letter-h/letter_h.3mf
```

One file, nine mesh objects: `letter_h` and eight `ink_text_front_1_*`
pieces, one per character. In the slicer, load it as a single object with
multiple parts and give the eight `ink_*` parts the lettering filament. The
tool checks the file after writing it: one object per body, and mesh volume
within 0.5 % of the bodies.

The bodies are not joined and not nested in a sub-component, for two
reasons. The lettering is flush, so joining it into the H leaves a plain H,
and the letters do not touch, so they cannot be one body. And Fusion now
creates a "Part" document by default, which can hold only one component:
`occurrences.addNewComponent` fails there with "Part Design documents can
only contain one component". The root is that component, so it is exported
whole.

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

A design with engraving (on the back, or an engraved front) also gets
`deboss_d`, 0.6 mm.

The blank is parametric. The lettering is fixed art laid out for these
values: small changes regenerate cleanly, but to resize the letter or change
the words, change the spec and regenerate so the lettering is laid out again.

## Stability

Lean needed to topple: as H 15.6 deg front/back, 35.8 deg sideways; as I
20.2 deg front/back, 51.6 deg sideways. Front/back as an H is the weak
direction, and `depth` is what buys more.

## Print

On its back, as modelled, no supports. Front face up: the lettering colour
only appears in the top 0.6 mm (three layers at 0.2 mm), so colour changes
are confined to the last layers. Two filaments. The word is 55 mm wide with
letters 6.3 mm tall (x-height); the thinnest stroke is 1.61 mm, four 0.4 mm
lines.

## Status (2026-12-06)

Written in a cloud session, then gated and run on a PC with Fusion.

- **Preflight passes** against the installed Autodesk stubs: 0 errors,
  0 warnings. The gate also reported that the stub fingerprint has drifted
  from the lock since a Fusion update; that is a repo-wide notice, not a
  finding on this script.
- **Built in Fusion on the first execute** (`letter_h_author.bundled.log`).
  Every closed-form check agreed to 0.00 %: block, fillet, chamfer,
  lettering, colour bodies. Verdict `pass_partial`: constraints, timeline,
  interference and liveness pass; clearance is skipped because none is
  declared. 9 bodies, 116 509 mm3, 11 timeline steps, 23 s.
- Only this design (`/promote` on the crossbar) has run in Fusion. The
  other directions have passed the dry run only.
- **Not yet printed.** Nothing here says the inlay prints cleanly or that
  the letter stands as well as the tip angles predict.
- **Dry run passes** for this design and for the other two directions, an
  engraved front, the widest and narrowest sizes the page allows, engraving
  on the back, and a set of glyphs with nested outlines. The authoring
  script runs unmodified against `tools/fake_fusion.py`, a stand-in that
  evaluates every expression, turns each sketch into regions and applies
  each cut and join to a simple solid model. That proves the script's
  bookkeeping: expressions, profile counts, which body each feature touches,
  the closed forms, mirrored lettering on the back. It proves nothing about
  Fusion itself: whether the fillet and chamfer solve, extrude directions on
  the real planes, timeline health, the verification stub.
