# Standing letter H (letter_h)

A desk present for a developer promoted from grade I to grade H.

A slab-serif "I" turned a quarter turn is an "H". Stood on its two legs the
block reads **H**; laid on one leg it reads **I** (the legs become the serifs,
the crossbar the stem). The crossbar is centred so both poses work.

![H pose and I pose](letter_h_preview.png)

72 x 100 x 30 mm, one body, 114.6 cm3.

## Files

| File | What |
|---|---|
| `letter_h_author.py` | Authoring script. Seven user parameters, one constrained sketch, extrude, fillet, chamfer, each step checked against a closed-form volume. **Source of truth.** |
| `letter_h_author.bundled.py` | Bundled artifact (buildkit inlined, verification stub appended). What is sent to Fusion. Generated, not committed. |
| `check_letter_h.py` | Offline check: independent mesh volume vs the script's closed forms, tip angles, mass. Writes the two files below. |
| `letter_h.stl` | Mesh from the same parameter table, print orientation. Printable as-is; regenerate after editing the table. |
| `letter_h_preview.png` | Offline render of both poses. |

## Parameters

| Name | Value | |
|---|---|---|
| `letter_h` | 100 mm | height standing as H |
| `letter_w` | 72 mm | width as H (height as I) |
| `leg_w` | 16 mm | leg width |
| `bar_t` | 16 mm | crossbar thickness |
| `depth` | 30 mm | front to back; sets tip resistance |
| `corner_r` | 2 mm | round on the through-thickness edges |
| `edge_ch` | 1 mm | chamfer round both faces |

Keep `letter_w > 2 * leg_w`, `corner_r < leg_w / 2`, `edge_ch < corner_r`.

## Stability (from `check_letter_h.py`)

Lean needed to topple: as H 15.6 deg front/back, 34 deg sideways; as I
21 deg front/back, 53 deg sideways. Front/back as an H is the weak
direction; `depth` is the parameter that buys more (35 mm gives 18.3 deg).

## Print

On its back (as modelled), no supports: every wall is vertical and the
bed-side rim is a 45 degree chamfer. The front face is the top surface, so
top-layer quality is what people see; ironing is worth turning on. About
50-65 g of PLA at 3 walls / 15 % infill.

## Rebuild

```
python -m fusionhelper.bundle artifacts/letter-h/letter_h_author.py
python -m fusionhelper.preflight artifacts/letter-h/letter_h_author.bundled.py   # must exit 0
python artifacts/letter-h/check_letter_h.py                                        # run from artifacts/letter-h
```

Then, in an EMPTY Fusion document, `python artifacts/biscuits/run_fusion.py
artifacts/letter-h/letter_h_author.bundled.py`.

## Status (2026-12-06)

Authored in a cloud session with no Fusion and no Autodesk stubs, so:

- **Not yet executed in Fusion.** No `FH_VERDICT1` exists for this part.
- **Preflight not yet passed against the locked stubs.** Against the old
  PyPI `adsk` 2.0.12157 stubs the lint rules R1-R11 raise nothing; pyright
  reports the three kit findings every script here gets on those stubs, plus
  `FilletFeatureInput.edgeSetInputs` and `BRepEdges` iteration, both of
  which the biscuit scripts use and ran live. Run the real gate before
  sending.
- Offline: mesh volume agrees with the script's closed-form oracles to
  0.001 %.
