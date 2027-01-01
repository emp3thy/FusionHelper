# Sail Lamp — design

**Date:** 2026-12-25
**Status:** Approved by the owner on 2026-12-28 ("I'm happy with the design"). Amended 2026-12-30 (section 5.7, approved by the owner that day): an 11 mm strip seat and a wire groove in each arm. Amended 2027-01-01 (section 5.8, at the owner's instruction): the top of the hull is flat. Amended again that day (section 5.9, at the owner's instruction): 0.1 mm of tolerance wherever parts join, and the tenon shortened so that the frame stands on the boom alone. All five printed parts and the assembled lamp are drawn in Fusion to the amended figures (2027-01-01, `artifacts/sail-lamp/README.md`); nothing is printed. Revised 2026-12-27 and 28: the sail is one piece, a "hat" that lowers over the wired frame, in place of two shells and loose panels. Section 8 lists the designer's calls, including two proposals the owner did not answer separately, which stand as written.
**Scope:** CAD (this repo), electronics, firmware mapping (`pixelatedleds` repo)

## 1. Intent

A desk lamp in the shape of a ship's sail made of tiers, taken from Portsmouth's
Sails of the South sculpture (BBC, <https://www.bbc.co.uk/news/articles/cqjp2v5nlw1o>).
An LED strip lies along the foot of every tier, on the batten ("arm") beneath
it, and shines up inside a one-piece translucent sail, so the sail becomes a
small sail-shaped screen of soft cells lit from below that can be seen from
either side. The effects already written in the `pixelatedleds` repo run on
it.

Why: a first LED-strip lamp that is recognisably the Portsmouth sail, has no
moving parts, and reuses firmware that already exists.

The sculpture is an example, not a model to copy. Proportions are chosen to
suit the strip and the printer.

## 2. Goals, non-goals, anti-goals

**Goals**
- Reads as a tiered sail on a mast, lit and unlit.
- Can be looked at from either side (owner's requirement).
- Runs the `pixelatedleds` effects through a new coordinate mapping only; the
  effects themselves are not edited.
- The structure (mast and arms) can be wired and tested bare, before the sail
  goes on, and the sail can be taken off again whenever the wiring needs
  attention.
- Every printed part prints without supports on the Bambu Lab H2C. One
  exception, by the owner's decision of 2027-01-01: the two round holes in
  the hull's transom, which the slicer may support.

**Non-goals**
- Dimensional accuracy to the sculpture; the third sail; lattice masts; rigging.
- Wi-Fi, app control, sensors, motion.
- RGBW strip or tunable white.

**Anti-goals** (failures even if it works)
- Individual diodes visible from the front.
- Putting the sail on or taking it off puts the mast or the wiring at risk.
- Effects need rewriting one by one to run on the sail.

## 3. Constraints

- Printer: Bambu Lab H2C, FDM, 0.4 mm nozzle, build volume 305 x 320 x 325 mm.
- Strips bend only across their flat face, never sideways.
- PLA softens at 55-60 C; parts that touch a strip are PETG (Bambu PETG HF).
- Teensy 4.0 is 3.3 V logic and not 5 V tolerant.
- CAD follows this repo's `fusion-design` skill: named parameters, no raw
  coordinates, offline preflight before Fusion, numeric verification after.
- Fusion scripts are committed in the session that writes them.

## 4. Approaches considered

**Data wiring**

| | Approach | Trade-off |
|---|---|---|
| A | One data wire per arm, 20 controller pins | Any strip can fail alone; 22 wires in the mast, five quad level-shifter chips |
| **B** | **Daisy chain; each strip's return wire doubles back along its arm to the mast** | **One pin, one level-shifter channel; a bad joint stops every strip after it** |
| C | One strip per tier running through the mast across both sails | Fewest joints; forces a fixed layout and puts data wires at the sail tips |

Chosen by the owner: **B**. Data has to link every strip in turn, and the
return wire is hidden inside the arm, which is made deeper to hold it.

**Layout**

| | Approach | Trade-off |
|---|---|---|
| 1 | Three sails at 120 degrees | True to "Tri-Sail"; 30 arms; only two sails seen at once |
| **2** | **Two sails in one plane, either side of the mast** | **One picture with the mast as a gap in it; the structure prints flat** |
| 3 | Two sails at an angle | Depth and shadow; structure must print in pieces or with supports |

Chosen (designer's call, not objected to): **2**.

**Structure and sails** — owner's decision: printed separately. The structure
is wired and tested first; the sail goes on afterwards. How the sail is made
changed on 2026-12-27; see "Sail construction" below.

**Strip position**

| | Approach | Trade-off |
|---|---|---|
| 1 | Strip under the arm above each tier, shining down | Diodes hidden from anyone looking down at the lamp; each band is brightest at its top, so fire and other rising effects read upside down within a band |
| **2** | **Strip in the top of the arm below each tier, shining up** | **Each band is brightest at its foot, so fire lights from below; the strip lies on the tier's longer edge; diodes are in line of sight from well above** |

Chosen by the owner: **2**, because effects such as fire make more sense lit
from the bottom.

**Faces** (added 2026-12-27, when the owner said the lamp can be seen from
either side)

| | Approach | Trade-off |
|---|---|---|
| 1 | Lit on the front only, with a closed back | Brightest face, simplest frame; from behind the lamp is a dark sail with a glowing edge |
| **2** | **Lit on both faces by the same strips** | **The same lamp from either side; each face dimmer, and one face shows the picture mirrored** |

Chosen by the owner: **2**.

**Sail construction** (settled 2026-12-27)

| | Approach | Trade-off |
|---|---|---|
| A | Loose panels: 40 flat-printed panels held in grooves in a frame of two shells, with the sail's edge closed by a printed rim, by wrap-round panels or by a pegged edge strip | Flat-on-the-bed finish on every face. Many parts and tight features; every way of closing the edge cost something: the rim stopped the panels sliding in, a folded panel had no precedent, and a pegged strip was one more part |
| B | Faces printed into two half-shells, as LED matrix makers print a diffuser into its grid | No loose panels, bed finish; the sail cannot come off, and the shells need a seam down the edge |
| **C** | **One-piece hat: the whole sail is a single translucent shell, printed standing up, lowered over the wired frame** | **Two printed parts in place of forty-two; no seam, no edge piece; the frame is tested bare and the sail lifts off. The faces show layer lines in place of the bed finish, and the print is tall and slim** |

Chosen by the owner: **C** ("the sail as a single piece that just gets put
onto the mast after the wiring is done like a big hat"). The owner had first
chosen loose panels printed flat (for the bed's translucent finish) with a
printed rim, then withdrew the rim because panels could no longer slide in,
and after looking at what other makers do settled on the hat. On the tall,
slim print the owner said: "the print will be fine. I'm entirely confident
in that."

What other makers do, from a web search on 2026-12-27 (model listings and
search summaries read; no build threads): pixel displays usually print the
diffuser into the frame; two-sided lightbox signs use a ring wall with flat
faces dropped in from outside; straight lightboxes and lithophane frames
slide panels in and cap the open end; curved lithophanes are printed standing
in their curved shape and never bent; lamps with curved bodies use one thin
shell printed upright and slipped over the LED core. No example was found of
a flat-printed sheet folded tightly round an edge.

**Seat for the hat** (2026-12-27; the owner asked for something that carries
the hat's whole weight on the base, is stable, looks good and lets the hat
come off easily)

Designer's proposal, drawn on the design page: a boom, the spar a real sail's
foot runs along. The hat's bottom rim stands in a groove round the top of a
dark rail fixed to the deck. Nothing holds the hat down but its weight; the
owner agreed to that (2026-12-27).

## 5. The design

Front view (not to scale):

```
            ^            <- headboard, closing the curve at the mast top
           -+-           top arm (no strip)
          --+--          lights tier 1 (2 pixels each side)
         ---+---
        ----+----
        ----+----
       -----+-----
       -----+-----
      ------+------
      ------+------      lights tiers 8-9 (6 pixels each side)
      ------+------
      ------+------      foot rail, lights tier 10 (6 pixels)
      \___ hull ___>
```

Outline (owner's decision): one elegant curve, not straight or slanted runs.
The curve itself is the designer's call: it springs from the mast tip, swells
out quickly and comes down almost vertical at the foot, where the sail is
widest. Reach from the mast at a distance Y below the mast tip:
`reach(Y) = 112 mm x sin(90 deg x Y / 290 mm) ^ 0.6`. The hat's outer edge
lies on this curve; the arm tips stop 4 mm inside it.

The design page (`artifacts/sail-lamp/design/index.html` in this repo) draws
all of this to scale; where they differ, this document rules. The page has
not been redrawn for section 5.7, so it still shows the 6 mm arms and the
12 mm frame, nor for section 5.8, so it still shows the hull's top rising
to the ends. The page's parameter table `P` and its
`hullSec()` and `sheer()` functions hold the hull's lines, which this
document gives only as proportions. Those lines are illustrative: the
builder may refine them, provided the supply fits, the ends rise no
shallower than 45 degrees and the proportions in 5.2 hold.

### 5.1 Parameters (defaults; all named parameters in CAD)

| Parameter | Default | Note |
|---|---|---|
| Pixel pitch | 16.67 mm (60 LEDs/m) | Decided by test T1; alternative 6.94 mm (144/m) |
| Tiers | 10 | |
| Foot width of each sail | 112 mm | The curve's widest reach, at the foot rail |
| Curve exponent | 0.6 | Smaller is fuller at the top |
| Arm length, top to bottom | 29.5, 49.0, 63.7, 75.7, 85.6, 93.8, 100.4, 105.5, 109.1, 111.3 mm | reach(Y) at each arm's top edge. These are the outline; each arm stops 4 mm short of it, inside the hat, with a square tip that clears the hat's rounded inner edge by 1.2 mm or more, measured square to the hat where it leans, for any skin up to 1.0 mm (builder's call; 3.5 mm left the top arm's corner 0.84 mm from a 1.0 mm skin, found in review on 2026-12-28) |
| Strip position | Foot of each tier, facing up | Owner's decision. Tier k's strip lies in the top of the arm below it; tier 10's lies in the foot rail; the top arm carries none |
| Pixels per tier, top to bottom | 2, 3, 4, 4, 5, 5, 5, 6, 6, 6 | Whole pixels that fit in the length of the arm below the tier, less 8 mm; 46 per sail, 92 in total (144/m: 5, 8, 9, 11, 12, 13, 14, 14, 14, 14; 114 per sail, 228) |
| Unlit length at each strip's outer end | 1 to 14 mm at 60/m | The price of a true curve; under 7 mm at 144/m |
| Foot rail length | 112 mm | Closes the bottom tier and carries its strip; same section as an arm |
| Tier pitch | 27 mm | Arm centre to arm centre |
| Frame depth | 13.5 mm | Mast and arms (section 5.7) |
| Arm section | 7 mm tall x 13.5 mm deep | Hidden behind a dark band of the hat |
| Strip step in arm top face | 2.5 mm deep, 11 mm wide | The width is the owner's figure. Open towards the frame's open side, so nothing overhangs in the flat print; a lip 2.5 mm wide stands along the closed side. The strip lies about in the middle of the lamp's depth. Test T1 compares 2.5 mm with 4 mm, which needs a taller arm |
| Return wire | In a groove 2.0 mm tall and 2.5 mm deep in the arm's open-side face | The owner's idea (section 5.7). From the wire notch to the arm's tip, behind the hat's dark band; at the tip the wall between strip and groove is cut away for 5 mm |
| Mast section | 14 mm wide x 13.5 mm deep | A wire channel 8 mm wide and 11 mm deep, open on the frame's open side, between two 3 mm side walls that run the mast's whole length |
| Wire notch at each strip | 3 mm long x 4 mm deep, as tall as the arm (7 mm) | The strip step stops at the mast's side. Four wires cross the mast wall through this notch (5 V, ground, data in, data back); it leaves 9.5 mm of wall under it. The owner's question on 2026-12-28: a step cut through the wall at full depth left the mast joined only by its 2.5 mm back at every arm |
| Hat's top above tier 1 | 20 mm | The headboard |
| Mast top below the hat's outer top | 3 mm | The mast stands 17 mm above the top arm, so its top corners clear the inside of the hat's cap by 1.5 mm (1.2 mm with a 1.0 mm skin). Found in review on 2026-12-28: a mast as tall as the hat's outer top held the hat 1.5 mm out of its groove |
| Mast tenon | 13.7 mm long, 30 mm wide | Wider than the mast, to make room for the bolt beside the wire channel; hidden in the boom. Passes through a slot in the boom and the plinth, 0.2 mm clear each side, and stops 0.3 mm above the deck lid (section 5.9; it was 14 mm and stood on the lid until 2027-01-01); held by one M3 bolt from under the deck, which pulls the foot rails onto the boom |
| Fixings | M3 bolts, none visible | Owner's decision. Mast to deck and boom to plinth: up through the deck lid from underneath. Deck to hull: up from the underside of the hull |
| Hat skin | 0.8 mm | Two passes of a 0.4 mm nozzle. Designer's call; test T1 compares thicknesses |
| Hat depth | 17.5 mm face to face | Clears the frame by 1.2 mm each side so that it slides on. Designer's call |
| Hat edge | Rounded, about 4 mm radius | Designer's call; any section prints, because the hat is printed standing |
| Hat height | 302 mm | The 297 mm sail plus a 5 mm skirt that stands in the boom's groove |
| Batten bands | 11 each side of the mast line, 7 mm tall | Dark layers of the hat in front of each arm and foot rail, running round the edge. Test T1 tries a taller band |
| Headboard | The top 20 mm of the hat, printed dark | Owner's decision (option D of four drawn on the design page): the sail's outline is one curve from foot to peak, as a yacht's mainsail reaches its masthead. It is now part of the hat, hollow, with the mast tip inside it; not lit |
| Boom | 243 x 22.5 mm, 8 mm tall | Dark. A groove about 1.4 mm wide and 5 mm deep runs round its top for the hat's skirt. Designer's proposal |
| Plinth | 176 x 22.5 mm, 6 mm tall | Under the boom, from 98 mm aft of the mast to 78 mm forward of it; printed onto the deck lid. It was sized to lift the boom clear of a bulwark that the flat top (section 5.8) has removed; it is kept at 6 mm |
| Sail angle on the hull | 12 degrees about the mast | Owner asked for the sail to be rotated slightly. The designer has read that as a turn about the mast, off the hull's centreline, and picked the amount; see assumption 14 |
| Hat mass | About 120 g | From the volume Fusion measured, 94,141 cubic mm, with PETG at 1.27 g per cubic cm |

Derived: overall width 2 x 112 + 14 = 238 mm. Frame length including tenon
20 - 3 + 10 x 27 + 7 + 13.7 = 307.7 mm, and its width 2 x (112 - 4) + 14 = 230 mm;
it lies flat on the bed (230 x 307.7 mm inside 305 x 320 mm, 6 mm spare each
end). The hat stands on
the bed: 238 x 17.5 mm, 302 mm tall, inside the printer's 325 mm height. Lit
band height 27 - 7 = 20 mm. Depth budget: 0.8 skin + 1.2 clearance + 13.5 frame
+ 1.2 clearance + 0.8 skin = 17.5 mm. Lamp height above the deck: 6 plinth +
8 boom + 297 sail = 311 mm.

### 5.2 Parts

Materials (owner's decision, 2026-12-28, unless marked):

| Part | Material |
|---|---|
| Hull, deck lid and plinth | Bambu PETG HF, white |
| Frame (mast and arms) | Bambu PETG HF, black |
| Hat | Bambu PETG translucent, clear |
| Hat's bands and headboard | Bambu PETG HF, black |
| Boom | Bambu PETG HF, black (designer's call, to match the mast) |

The design was first drawn for a white frame and a translucent white hat;
what the change means for the light is in section 5.3.

1. **Frame** — the mast with its wire channel, 20 arms and two foot rails
   with their strip steps and wire grooves, and the tenon, in one
   piece. Black PETG HF, printed
   lying on its back with its open side up, so the wire channel and every
   strip step and groove are open pockets and nothing overhangs. It carries all the
   wiring and is tested bare. The hat is clear, so the frame shows through
   it: the mast and arms read as a dark mast and battens, and on the
   frame's open side the strips and the wires in the channel may show too
   (test T1). The top arm carries no strip.
   The tenon is a close fit in a slot through the boom and the plinth and
   stops 0.3 mm above the deck lid (section 5.9). One M3 bolt comes up through the lid into the foot
   of the mast, beside the wires, and pulls the foot rails down onto the
   top of the boom (designer's call). The foot rails, 230 mm from end to
   end and seated on the boom, are what steady the frame; the slot stops it
   turning and the bolt holds it down. The bolt is reached with the deck
   off the hull, so the frame can come out again.
2. **Hat** — the sail (owner's decision): both faces, both curved edges and
   the headboard as one shell 0.8 mm thick in translucent clear PETG, open
   at the bottom. Printed standing up in the shape it will have, so the
   curved edge needs no forming: below the headboard the outline leans at
   most 41 degrees from upright. Inside the headboard the outline leans
   further, and it ends at the mast top in a small flat cap; see assumption
   25. The battens and the headboard are colour changes by layer, in black:
   a band 7 mm tall in front of every arm and foot rail, and the top
   20 mm. The CAD model carries each band as a body of its own, and the
   print file as two parts, one clear and one black (2026-12-30, after the
   owner found no stripes on the model). A printed stripe over the mast
   would need a colour change within
   every layer, so the hat has none; the black mast shows through the
   clear skin as a dark stripe. The sail is widest at its foot, so the hat
   passes over every arm as it is lowered, and lifts off the same way with
   no tools. Whether the faces are flat or have a slight belly to stiffen
   them is left to the builder.
3. **Boom and plinth** — the hat's seat (designer's proposal, in answer to
   the owner's request for something that carries the hat's whole weight on
   the base, is stable, looks good and lets the hat come off easily). The
   boom is a dark rail the length of the sail's foot with a groove round
   its top. The hat's skirt stands in the groove, so the boom carries the
   hat all the way round its rim and stops it shifting sideways; the frame
   inside keeps it upright. Nothing holds the hat down but its weight
   (agreed by the owner). The plinth under the boom is printed onto the
   deck lid and lifts the boom 6 mm above the deck and the hull's rim. A slot through both takes the
   mast's tenon, and the mast wires pass down through it into the hull. The
   boom is printed the way it stands, so the groove needs no supports. The
   boom is held to the plinth by M3 bolts that also come up through the deck
   lid, so no fixing shows anywhere above the deck (owner's decision: M3
   bolts, out of sight under the deck).
   The owner asked whether the mast could be printed onto the deck. It
   cannot be one print: the frame has to lie flat for its arms to print,
   the deck is at right angles to it, and together they are larger than the
   bed. The deck lid with its plinth, the boom and the frame are instead
   fixed together into one assembly, which lifts off the hull when the
   deck bolts are taken out.
4. **Base** — a slightly stylised hull (owner's decision), curved and sleek
   and not blocky (owner's request), based on the shapes of real sailing
   yachts (owner's request) and sized round the supply (designer's call):
   about 284 mm long and 80 mm across at its widest, and 46 mm high all
   the way round (section 5.8; until 2027-01-01 it was 290 mm long, 46 mm
   high at its lowest and 53 mm at the bow).

   What the yachts showed (sailboatdata.com figures and line drawings, read
   2026-12-27):

   | Boat | Length overall / beam | Waterline / length overall |
   |---|---|---|
   | Dragon | 4.5 | 0.65 |
   | Knarr | 4.4 | 0.67 |
   | Soling | 4.3 | 0.76 |
   | Swan 36 | 3.7 | 0.73 |
   | Nordic Folkboat | 3.5 | 0.78 |
   | Etchells | 3.5 | 0.83 |
   | Contessa 32 | 3.4 | 0.75 |
   | X-99 | 3.3 | 0.85 |
   | Hallberg-Rassy 342 | 3.0 | 0.88 |
   | J/99 | 2.9 | 0.88 |
   | J/24 | 2.7 | 0.83 |
   | Pogo 30 | 2.5 | 1.0 |

   The drawings of the Dragon, the Knarr and the Swan 36 share one look: a
   leaf-shaped deck widest near or a little aft of the middle, the stern
   drawn in to a small transom, a raked or spoon bow, a counter stern (on
   the Swan the transom leans forward), low sides, and a sheer line that
   dips towards the stern and rises to the bow. The bow rises about twice as
   much as the stern.

   What the base takes from them (all the designer's calls):
   - Proportions of the cruiser-racers: length over beam 3.6 (Swan 36 3.7,
     Contessa 32 3.4) and a flat bottom 78% of the length (their waterlines
     are 73-75%). The Dragon's 4.5 would make a 360 mm hull, which does not
     fit the bed.
   - Deck outline widest 55% of the way aft from the bow, drawn in to a
     transom 63% of the full beam.
   - A raked stem and a short counter under a transom that leans forward,
     as on the Swan 36.
   - No sheer line: the top is flat (owner's decision, 2027-01-01, section
     5.8). Until then it was lowest a third of the way from the stern and
     rose 7 mm to the bow and 3.5 mm to the stern.
   - A painted waterline 15 mm up: dark below, light above. A real yacht
     shows about a tenth of its length as side above the water; the supply
     makes this hull 46 mm tall, 16% of its length, and the dark lower band
     brings the light part down to about 11%.

   Where the lamp departs from a yacht, and why:
   - The ends rise at 45 degrees and no shallower, so the hull prints
     upright with no supports. The long, low overhangs of a Dragon or a
     Knarr would need them.
   - The supply needs 55 mm of clear width over 167 mm of the length, so the
     ends are fuller than a yacht's. The drawn lines leave about 1 mm each
     side at the supply's two ends, 3 mm above the bottom.
   - There is no keel or rudder; the bottom is flat and the hull sits on it.
   - The deck is flat, set inside the hull, level with the hull's rim all
     the way round (section 5.8; before that the sides stood up to 7 mm above
     it as a low bulwark). It is a separate lid that lifts off to
     reach the electronics and is bolted to the hull with M3 bolts that do
     not show (owner's decisions, 2026-12-27 and 28). The designer's reading
     of "under the deck so are invisible": the bolts come up from the
     underside of the hull, through posts inside it, into threaded inserts
     in the underside of the lid, which is about 4 mm thick to take them.
     The lamp is turned over, with the hat off, to undo them. The seam is
     a 0.1 mm line on top, 2 mm in from the hull's outside, now that no
     bulwark hides it (0.1 mm since the lid's edge was made to lean with the
     hull, section 5.8). The boom stands on a plinth 6 mm tall, which was sized
     to clear the bulwark and now carries it 6 mm above the rim. With the
     8 mm boom this puts the sail's foot 14 mm above the deck and the top of
     the lamp 311 mm above it.

   The hull fits the bed (284 mm on the 305 mm axis). Because the sides
   round in, the aluminium plate sits inside the walls. Vented. Along its
   length: 42 mm in the stern for the mains lead, its fuse and the pattern
   knob, then the 167 mm supply on an aluminium plate that forms the floor,
   then the bow, which holds the controller, level shifter and capacitor.
   The mast stands amidships, plugged into the boom and plinth; nothing but
   the mast wires goes below the deck, through a hole under the tenon. A
   plug and socket in those wires, just under the deck, lets the deck come
   away with the mast on it. The
   boom and plinth are turned 12 degrees, so the sail sits at an angle to
   the keel and its forward end hangs over the side of the bow. The supply (0.42 kg) and its plate are the ballast (owner likes
   the supply as ballast).

   Inside the base (layout is the designer's call; the owner asked for it to
   be drawn):
   - Stern: the transom is about 48 mm wide and 34 mm tall, too small for a
     plug-in mains inlet beside the knob. The mains lead is fixed: it comes
     in through a strain-relief gland on one side of the transom and passes
     a fuse inside; the pattern knob is on the other side. The transom leans
     forward, so the knob faces up and back. Three short mains wires go to
     the supply's input terminals, which face the stern. Mains wiring stays
     in the stern.
   - Middle: the supply, input terminals aft, 5 V terminals forward (the
     datasheet's drawing puts them at opposite ends).
   - Bow: one controller board carrying the Teensy, the level shifter with
     its resistor, and the capacitor. The hull narrows towards the keel in
     the bow, so the board sits on a shelf near deck level.
   - 5 V and ground: a short pair from the supply's forward terminals to the
     board, and a heavier pair back over the top of the supply (11 mm of
     room under the deck) to the foot of the mast and up it.
   - Data: from the level shifter, beside that pair, up the mast.
   - Knob lead: three thin wires from the stern along the side of the supply
     away from the mains lead, to the board.
   - There is no battery; the lamp runs from the mains.

   As built in CAD (2026-12-30). The owner asked for the hull and deck before
   test T3, and for a plug hole, a dial (a standard potentiometer) and a way
   to bolt the Teensy in place. These are the builder's calls; where they
   differ from the text above, they replace it:

   | Call | Value |
   |---|---|
   | Sides | One lean of 5.6 degrees, inward towards the bottom, in place of the design page's four-point section; a 45 degree chamfer 2.5 mm tall along the bottom edge of the two sides |
   | Wall and floor | 2.0 mm. By calculation the supply's lower corners clear the walls by 0.79 mm aft and 0.82 mm forward, straight across the hull |
   | Waterline | The hull is cut into two bodies 15 mm up, `hull_under` and `hull_topsides`, both white for now; the slicer can give the lower one another filament |
   | Deck lid | 4 mm thick, its top at 46 mm; it rests on four posts, with no ledge. Its edge leans with the hull and stands 0.1 mm from it (owner's decision, 2027-01-01, section 5.8): 5.6 degrees at the sides, with the stem at the bow. The stern end is upright, 0.1 mm from the transom at deck level and about 1.1 mm at the lid's underside, because the transom leans forward over the opening and the lid drops straight in |
   | Deck posts | Four, 9 mm across: 28 mm from the stern, 14 mm either side of the centreline, and 216 mm from the stern, 21 mm either side |
   | Deck bolts | M3 x 14 from under the hull, tapping 2.6 mm pilots 3.4 mm deep in the lid, in place of threaded inserts. The head's bore is 6.5 mm across and 30.5 mm high, then a 45 degree cone. By calculation a 5.5 mm head seats on the cone at 31 mm and the bolt's tip stops at 45 mm: 3 mm into the pilot, 0.4 mm short of its end and 1.0 mm below the deck |
   | Mast and sail | The mast stands 145 mm from the stern. The end of the frame with the mast bolt is the sail's forward end and points to starboard of the bow, so the frame's open side faces starboard |
   | Holes under the mast | The tenon slot, 30.4 x 13.9 mm, goes through the plinth only and the tenon's foot stops 0.3 mm above the lid; through the lid, a 3.4 mm hole for the mast bolt and an 8 x 11 mm hole for the wires |
   | Boom bolts | Two, M3 x 14, through lid and plinth, 60 mm either side of the mast along the sail |
   | Plug cable | A 12.5 mm hole for a PG7 gland, on the starboard side of the transom, 8.5 mm off the centreline and 28 mm up |
   | Dial | A 7.0 mm hole (the size the owner gave on 2026-12-30) for a 16 mm potentiometer with an M7 bush, on the port side, 10.75 mm off the centreline and 28 mm up. The transom is about 40 mm wide inside, so this gland and this pot are about the limit |
   | Transom holes | Round (owner's decision, 2027-01-01: the slicer decides whether their tops need supports). Until then they were teardrops, closing to a point above at 45 degrees |
   | Controller board | A stripboard 44 x 28 mm, its aft edge 212 mm from the stern, on four pillars 7 mm across with their tops 31 mm up, held by M3 bolts tapping 2.6 mm pilots, in place of a shelf near deck level. The Teensy 4.0 has no mounting holes, so the board that carries it is what bolts down |

   The owner gave the dial's hole as 7 mm on 2026-12-30. The sizes of the
   gland, the potentiometer's body and the board are defaults the owner has
   not yet confirmed. The five parts were then put together in one Fusion
   document (owner's request): 283.5 x 80 x 357 mm, with no two bodies
   overlapping. Each part is a component of its own there (owner's request):
   `hull`, `deck`, `boom`, `frame` and `hat`. The boom's forward end passes
   6.0 mm above the hull's rim at the starboard bow, measured in that
   document (0.77 mm over the bulwark before the top was made flat). Details are in `artifacts/sail-lamp/README.md`.

### 5.3 Light path

Each tier is a shallow box: an arm above, an arm below, the mast
at one end, and the hat's skin on both faces and round the outer
end. The strip lies on a step in the top face of the lower arm, about in the
middle of the lamp's depth, facing up (owner's decision). Its light bounces
off the arm above and the inside of the skin, and both faces and the edge
glow, brightest at the foot, so effects such as fire light from below. The
hat's dark band stands in front of each arm.

This light path was drawn for white arms and a translucent white skin. The
owner has since chosen black arms and a clear skin (2026-12-28). Black arms
absorb the light a white arm would have bounced back, and a clear skin
scatters less of the passing light towards the viewer. The tiers are
therefore expected to be dimmer, to fade more towards the top, and to show
the diodes, the frame and the wiring more plainly than first designed for.
How much is not known; test T1 is printed in these materials and settles it
(assumptions 32 and 33).

Both faces are lit by the same pixels, so one face shows the picture
mirrored. Which face reads the right way round is one flag in the mapping.
Each face is dimmer than a one-sided lamp's would be, because the light
leaves through two faces and the edge and no white back wall sends it
forward. How much dimmer is not known; test T1 compares a face with and
without a white card held against the other one.

Nothing divides the pixels within a tier, so neighbouring pixels blend into
each other along it. The arms divide the tiers, but the hat clears them by
1.2 mm each side so that it can slide, and some light passes through that
gap from tier to tier. The sail should still read as ten horizontal bands,
each a soft row of light, a little softer than a sealed box would give. How
far neighbours and tiers blend is settled by test T1.

Known limits:
- Up to 14 mm at the outer end of a strip carries no pixel, so the outer
  end of a band may be dimmer than its middle. The strip lies on the tier's
  longer, lower edge, so the unlit stretch is at the band's widest corner.
- The dark band hides the diodes only from about eye level. On the frame's
  open side nothing else stands in front of them: the top of each diode
  starts to come into view over the band from about 8 degrees above level,
  and all of it is in view from about 13 (designer's arithmetic, assuming a
  diode 3.5 mm wide whose top is 1.25 mm below the top of the band, 5.5 to
  9 mm behind the skin). On the closed side the arm's lip hides them up to
  about 35 degrees. The diodes may show through the skin as bright spots.
  These angles were worked out for the 9.5 mm seat drawn first and have
  not been worked out again for the 11 mm one. Test T1 checks this. The
  cheapest cure is a taller dark band, which is
  only a change of the layer at which the colour changes: 2 mm more hides
  the diodes up to about 20 degrees and leaves an 18 mm lit band. The other
  is a 4 mm step in an arm 8.5 mm tall, which makes the frame 1.5 mm longer
  and still fits the bed.
- The mast is a dim stripe about 39 mm wide between the nearest pixels of
  the two sails (14 mm mast, two 4 mm end margins, two half pitches). The
  skin over it is lit only faintly, from the side.


### 5.4 Wiring

- Two power wires run up the mast as a bus. Each strip has its own short feed
  to the bus at the mast end (soldered or a small connector: builder's choice).
- Data enters each strip at the mast end. A thin return wire runs from the far
  end of the strip back along the arm to the mast, then on to the next strip.
- Chain order: tier 1 left, tier 1 right, tier 2 left, and so on down.
- About six solder joints per strip: four strip pads and two bus taps, about
  120 in total.
- The strips lie in arms 2 to 10 and the foot rail. The top arm is a plain
  cap, so the power bus stops at the second arm.
- Each return wire lies in the groove in its arm's open-side face, behind
  the hat's dark band, and drops into it at the arm's tip (owner's idea,
  section 5.7).
- Everything is laid onto the bare frame while it lies on its back. The
  frame then stands in the boom and is tested; the hat goes on last and
  comes off again whenever the wiring needs attention.
- The mast wires end in a connector just under the deck: a power pair rated
  for the full-white current, and data. The deck, with the mast on it,
  unplugs from the hull there.

### 5.5 Electronics

- Teensy 4.0 in the base, as in `pixelatedleds`.
- One data pin through a 74AHCT125 level shifter, with a 300-500 ohm series
  resistor on the controller board at the level shifter's output, so that
  no component sits in the mast (designer's call).
- No current cap (owner's decision). The supply and the mast power wires are
  sized for the worst case at the chosen pitch instead: 92 x 60 mA = 5.5 A at
  60/m, about 13.7 A at 144/m (228 pixels). The builder picks the wire gauge
  for that current and sizes the mast channel to hold it.
- Supply (owner's requirement): 5 V, at least 12 A, preferably 18 A or more,
  and nowhere near its limit with every pixel at full white; the owner has
  since suggested 60% as the most it should run at, and wants a slim unit so
  the base can be small. Chosen by the owner, to be bought from TME (183 in
  stock at 42.63 GBP ex VAT on 2026-12-26): Mean Well UHP-200A-5
  (5 V, 40 A, 200 W, fanless, 167 x 55 x 26 mm, 0.42 kg, output adjustable
  4.7-5.3 V). Full white loads it to 14% at 60/m and 34% at 144/m. It also
  powers the Teensy. The LSP-160-5T proposed first (32 A, 194 x 55 x 20 mm)
  was not available to the owner.
- Mean Well rates both slim families only when screwed to a 380 x 380 x 3 mm
  aluminium plate. This lamp uses about a third of the rating at most, on a plate the
  size of the base. That is the designer's judgement, not a datasheet figure:
  test T3 (section 6) measures the case temperature at full white before the
  base is finalised. If it fails, the fallback is the LRS-100-5, which is
  rated in free air.
- Alternatives checked: LRS-100-5 (18 A, 129 x 97 x 30 mm, no plate needed;
  31% at 60/m, 76% at 144/m), LRS-75-5 (14 A, 99 x 97 x 30 mm; 39% at 60/m,
  98% at 144/m), UHP-200-5 (40 A, 194 x 55 x 26 mm).
- The supply is an open-terminal mains unit. It sits in the base (designer's
  call) so the 5 V leads stay short: the base is vented and has a fixed, fused
  mains lead held by a strain-relief gland, an earth bond to the supply case
  and covered terminals.
- 1000 uF capacitor across the supply in the base.
- Narrow 5 V RGB addressable strip that lies flat in the 11 mm seat (section
  5.7), bought for this build. The strip itself has not been measured here
  (assumption 47).
  A web search on 2026-12-27 (listings read, nothing bought) found 60 LEDs/m
  strip at 4 mm (SK6812 in the 3535 package, about 30 mA a pixel), 5 mm
  (Adafruit Mini Skinny NeoPixel) and 6 mm (SK6812 in the 5050 package). At
  144 LEDs/m the narrowest found was 7 mm, which fits the 11 mm seat.
  The smaller packages draw less than the 60 mA budgeted and are
  dimmer. Both offcuts in test T1 should use the same package, so that the
  test compares pitch and not brightness.
- No heat limit in firmware (owner's decision, from experience: their
  400-LED wall lamp in Bambu PETG HF does not get warm). Brightness is set
  for looks, starting from the repo's value of 64 out of 255.
- Pattern selection by a potentiometer on the transom of the base. Its
  first position is off: the lights go dark and the supply stays powered.

### 5.6 Firmware (in `pixelatedleds`)

What is there today (`AllEffects_FastLED/AllEffects_FastLED.ino` on `main`):
effects draw through `XY(x, y)` into one `leds[]` array; output is already a
single pin (`WS2811`, `GRB`, pin 5); the pattern number comes only from the
simulator's on-screen slider. The potentiometer read was removed when the
simulator was added, and CI compiles the sketch for Teensy 4.0.

Changes for the sail:
- The sail is a second build target beside the 60 x 60 frame, selected at
  compile time, so both keep compiling in CI (designer's call).
- Logical grid: columns = 2 x widest arm + mast columns, rows = tiers. The
  mast columns stand for the gap at the mast and are never shown, so motion
  crosses the mast at about the right speed. The nearest pixels of the two
  sails are 39 mm apart at 60/m, which is 2.3 pitches, so one hidden column
  between them is the closest fit; at 144/m they are 29 mm apart, 4.2
  pitches, so three. The grid is 13 x 10 at 60/m and 31 x 10 at 144/m.
- Effects draw into the logical grid unchanged. Before each frame is sent, the
  cells that exist are copied to the physical chain of 92 pixels. Cells outside
  the sail are simply not copied, so effects that read neighbours back still
  work.
- The grid, the mapping and the pixel count are all generated from the
  "pixels per tier" table, so changing pitch after test T1 changes one table.
- Hardware builds read the pattern from a potentiometer on an analogue pin,
  with hysteresis; the simulator keeps its slider. The lowest position of
  the knob turns the lights off.
- One flag mirrors the columns, to choose which face of the lamp shows the
  picture the right way round (designer's call).
- A short allow-list of effects that read at this size; chosen in the simulator
  (test T2).
- One new static effect: white at the foot fading to blue at the top, after
  the sculpture's night lighting (designer's call; drop if unwanted).

### 5.7 Amendment, 2026-12-30: an 11 mm strip seat and a wire groove in each arm

**Status:** approved by the owner on 2026-12-30 and built in Fusion the same day
(plan: `docs/superpowers/plans/2026-12-30-sail-lamp-wire-groove.md`); not
printed. The rest of this document has been brought into line, except the
sight-line angles in section 5.3 and assumption 13, which were worked out for
the 9.5 mm seat and have not been recalculated; where a figure
here still differs from one elsewhere, this one stands.

**Why.** The owner, looking at the drawn frame: the strip needs a seat 11 mm
wide (9.5 mm was drawn), and the data wire needs a run of its own from the far
end of each arm back to the mast, because the strips are daisy-chained. The
9.5 mm step was sized for a strip 7 mm wide or less with the wire lying beside
it; an 11 mm seat leaves the wire nowhere to go.

**Approaches.**

| | Approach | Frame depth | Trade-off |
|---|---|---|---|
| A | A trough beside the strip, on the open side | 16 mm | Wire reachable with the strip in place; the sail 4 mm thicker, the boom and plinth 4 mm wider |
| B | A trough cut under the strip's outer edge | 13.5 mm | Sail 1.5 mm thicker; the wire is laid first and covered by the strip |
| **C** | **A groove along the arm's side face, behind the hat's black band** | **13.5 mm** | **The owner's idea. Sail 1.5 mm thicker, the wire reachable with the strip in place and hidden by the band; the arm and the band grow 1 mm taller to leave material round the groove** |

Chosen by the owner: **C**.

**The design.**

| What | Was | Now | Note |
|---|---|---|---|
| Strip seat width (`step_w`) | 9.5 mm | 11 mm | The owner's figure |
| Frame depth (`frame_d`) | 12 mm | 13.5 mm | The 2.5 mm lip on the closed side stays |
| Arm and foot rail height (`arm_h`) | 6 mm | 7 mm | 2.5 mm strip step, then 4.5 mm of arm holding the groove |
| Wire groove | none | 2.0 mm tall, 2.5 mm deep, in the open-side face of every arm and foot rail that carries a strip (20 in all) | 1.25 mm of arm above it and below it. It runs from the mast's wire notch to the arm's tip and is an open pocket in the flat print, so nothing overhangs. Room for the one return wire each arm needs; two wires 1.2 mm across would fit only one behind the other, not side by side. No wire has been measured (assumption 45) |
| Crossing at the tip | none | The wall between the seat and the groove is cut away for the last 5 mm of the arm | The wire drops from the strip's end into the groove there |
| Hat's dark bands (`band_h`) | 6 mm | 7 mm | Each band covers its arm and the groove; the lit band between two dark ones is 20 mm (was 21) |
| Mast wire channel and the lid's wire hole | 8 x 9.5 mm | 8 x 11 mm | The channel is as deep as the strip seat |
| Hat depth (`hat_d`) | 16 mm | 17.5 mm | Same 1.2 mm clearance to the frame each side |
| Boom and plinth width | 21 mm | 22.5 mm | |
| Plinth length | 180 mm | 176 mm | 2 mm off each end, to stay 1.5 mm inside the lid's edge; hidden under the boom |
| Tenon and its slot, across the sail | 12 mm (slot 12.4) | 13.5 mm (slot 13.9) | |
| Frame, flat | 230 x 307 x 12 mm | 230 x 308 x 13.5 mm | Fits the bed |
| Hat height; lamp height | 301 mm; 356 mm | 302 mm; 357 mm | |
| Hull | | unchanged | |

All of these pass the fit rules in `sail_geom.check` and `hull_geom.check`
(run on 2026-12-30 with the new figures). The frame, the hat, the boom and the
deck were rebuilt on 2026-12-30 and the whole lamp assembled again: no two
bodies overlap, and the wider boom passes 0.77 mm above the hull's side at the
starboard bow (0.80 mm before). Test T1's pieces follow the new figures; any
printed before this are superseded.

**Left to the builder:** the groove's exact size once the real wire is in
hand; the shape of the crossing at the tip.

### 5.8 Amendment, 2027-01-01: the top of the hull is flat

**Why.** Looking at the drawn hull and deck, the owner saw that the deck does
not reach the bow and that the top of the hull had a slight curve, and said:
on an FDM printer that is not a shallow curve but a shallow set of steps, so
flatten the top of the hull. The rim rose 7 mm to the bow over 190 mm: at a
0.2 mm layer that is 35 steps, one about every 3 mm of length near the bow
and much longer ones near the low point.

**What changed (built 2027-01-01).**

| | Was | Is |
|---|---|---|
| Top of the hull | A sheer line, 46 mm at its lowest, 53 mm at the bow, 49 mm at the stern | Flat, 46 mm all round: one plane |
| Deck and rim | The sides stood up to 7 mm above the deck | The deck's top is level with the rim all round |
| Bow | The stem rose to a point 290 mm from the stern | The stem keeps its drawn slope and is cut off at 46 mm: the hull is 283.5 mm long and the bow ends in a flat 8.7 mm wide |
| Stern | The transom leant forward 8 mm in 34 mm of height | 8 mm in 31 mm, so the lid's stern end moves 0.01 mm and stands 0.3 mm from the transom at deck level |
| Boom over the rim, starboard bow | 0.77 mm | 6.0 mm |
| Gland's nut and pot's body to the sides | 0.85 and 0.51 mm | 0.92 and 0.60 mm |
| Hull | 290 x 80 x 53 mm, 92.8 cm3 | 283.5 x 80 x 46 mm, 90.3 cm3 |
| Below the deck | | Unchanged: the supply's bay, the posts, the pillars and the board |

Three spec keys went with it (`sheer_low`, `sheer_bow`, `sheer_stern`).

The same day the owner asked why the two holes in the transom were not round,
and chose round holes, leaving supports to the slicer. They are now plain
circles, 12.5 and 7.0 mm, at the same centres. The hull's overhang check
leaves those two holes out.

Last that day, the owner saw that the deck's edge was square to its underside
while the hull's side leans, and asked for the deck's edge to have the hull's
angle with a gap of 0.1 mm on each edge. Until then the lid was upright-edged
and 0.3 mm inside the hull at its underside, which left 0.7 mm at the sides
and about 4 mm at the bow on top.

| Edge | Is |
|---|---|
| Sides | Lean out 5.6 degrees with the hull's sides, 0.1 mm inside them at every height |
| Bow | Leans forward with the stem, 47 degrees from the deck, 0.1 mm from its wall; the lid's top reaches 3.7 mm further forward than its underside |
| Stern | Upright, 0.1 mm from the transom at deck level, about 1.1 mm at the underside |

`lid_fit` is 0.1 (was 0.3). In the assembled model the least distance from
deck to hull is 0.090 mm and nothing overlaps.

**Designer's calls on this, not yet seen by the owner.**

- *The stern end stays upright.* The transom leans forward over the opening
  by 1 mm in the lid's thickness. An edge that followed it would be wider
  than the opening above it and could go in only tilted, stern first; with
  0.1 mm all round that is not workable. Seen from above the seam is 0.1 mm
  there as elsewhere.
- *0.1 mm is the drawn gap, not a promise about the print.* On a 5.6 degree
  lean, each 0.1 mm of excess width on a side holds the lid about 1 mm
  higher. See assumption 51.

**Designer's calls, not yet seen by the owner.**

- *Slice the top off; do not redraw the bow.* Keeping a point at the bow with
  a flat top means moving the stem's slope forward by at least 4 mm, because
  from the waterline to a point 7 mm lower it would rise at only 41.5
  degrees, under the 45 the hull needs to print without supports. That was
  tried first: it lowers the floor under the two forward board pillars to
  where the leaning sides are closer, the pillars met the side, and the hull
  built that way failed its parameter-edit check. Slicing leaves everything
  below the deck as it was.
- *The plinth stays 6 mm tall.* Nothing now needs clearing, so it could be
  lower; changing it would lower the boom, the frame and the hat by the same
  amount and means rebuilding the deck and the lamp. Left for the owner.
- *The seam round the deck shows on top.* It was a 0.3 mm gap at the lid's
  underside (0.7 mm on top), 2 mm in from the outside, where the bulwark used
  to hide it from the side; it is 0.1 mm since the lid's edge leans.

### 5.9 Amendment, 2027-01-01: no part is held by two faces at once

**The owner's rule.** Told that the boom lay flush on the plinth and the hat's
foot flush on the floor of its groove, the owner said: "nothing should be
flush - a 3d printer has a tolerance of .1mm so it can vary by that amount.
We need to have that tolerance built into all pieces that join/attach to each
other".

**What was found.** Every joint between two printed parts was gone through.
All the fits already had 0.1 mm or more: the lid in the hull (0.1 mm), the
tenon in its slots (0.2 mm each side), the hat's wall in the groove (0.3 mm
each side), the hat round the frame (1.2 mm or more), the bolts in their
holes (0.2 mm each side). One joint was at fault. The tenon was 14 mm long,
exactly the plinth's 6 mm and the boom's 8 mm together, so the frame was held
by two faces at once: its tenon's foot on the lid and its foot rails on the
boom's top. Which of the two took it would have hung on three printed sizes,
and with it whether the mast bolt clamped the rails down or left them
standing off the boom.

**The change.** The tenon is 13.7 mm long. Its foot stops 0.3 mm above the
lid; the frame stands on the boom's top by its foot rails, 230 mm from end to
end, and the mast bolt pulls it down onto them. The T1 stub's tenon is 7.7 mm
for the same reason: 0.3 mm less than the boom it stands in. The frame and
the stub were rebuilt; nothing else changed shape. The assembled lamp's
script now measures every joint and stops if one is outside its limits
(`artifacts/sail-lamp/README.md`, "Joints").

**Designer's calls, not yet seen by the owner.**

- *The face a part stands on still touches.* The lid on its posts, the boom
  on the plinth, the frame's rails on the boom and the hat's foot on the
  groove's floor are drawn touching. A gap drawn there would close when the
  bolts are tightened, or under the hat's own weight, so it would change
  nothing in the printed lamp. The rule is applied as: one such face for each
  part, and clearance everywhere else. See assumption 53.
- *0.3 mm under the tenon, not 0.1 mm.* Three printed sizes meet there
  (plinth, boom, tenon), each of which can be 0.1 mm out.
- *Faces drawn level are left level.* The lid's top with the hull's rim, and
  the boom's sides with the plinth's, will show the printer's error as a
  small step. Neither stops anything going together. A deliberate step or
  shadow line at either is a matter of looks, left for the owner.
- *Holes for bought parts are not eased.* The dial's hole stays at the
  owner's 7.0 mm and the gland's at 12.5 mm. See assumption 55.

## 6. Tests before the full build

- **T1 — two-tier test piece.** A stub of the frame (a length of mast with
  three arms each side, so two tiers) and a slice of the hat two tiers tall
  to drop over it, printed standing up with its dark bands, plus the boom
  with its groove (the slice is as wide as the sail's foot, so the test
  uses the whole boom, and the stub's tenon is 7.7 mm, 0.3 mm less than the boom's 8 mm). One side of the frame has the 2.5 mm
  strip step in the 7 mm arm, the other a 4 mm step in an arm 8.5 mm tall;
  both have the wire groove. Try a
  60/m and a 144/m offcut, and slices with a 0.6, 0.8 and 1.0 mm skin and
  with a 7 mm and a 9 mm band. The owner judges it by eye, seated at a
  desk with the piece at arm's length. Settles: step depth, pixel pitch,
  skin thickness, band height, whether the dark bands are dark enough with
  light behind them, how the layer lines look on a lit face, how far
  neighbouring pixels blend, how much light passes between tiers, how much
  brighter the foot of a band is than its top, how bright a face is with
  and without a white card held against the other face, whether the diodes
  show through the skin from above, how much of the frame, the strips and
  the wires shows through the clear skin from each side, whether the return
  wire fits its groove and stays hidden behind the band, whether the frame
  prints cleanly
  without supports, whether the slice slides on and off easily, and
  whether it stands in the groove without rocking. It does not test the
  full-height print, which the owner is confident of.
- **T2 — simulator.** Build the repo's browser simulator with the sail
  mapping and look at every effect at both candidate grids (13 x 10 for 60/m,
  31 x 10 for 144/m). It does not wait for T1.
- **T3 — supply on a small plate.** Screw the supply to an aluminium plate the
  size of the base, load it with the full-white current of the chosen strip
  for an hour inside a rough stand-in for the base, and measure the case
  temperature. Settles: whether the slim supply can be used on a base-sized
  plate, or the lamp falls back to the LRS-100-5 and a squarer base.

## 7. Left to the builder

- Exact wire channel, strip step and arm-tip geometry, within "no supports".
- The hat's section: flat faces or a slight belly, the edge radius, and how
  the peak is closed.
- The boom's groove and its fit to the hat's skirt; how many
  bolts hold the boom to the plinth.
- Whether each M3 bolt cuts its own thread, as drawn, or goes into an insert.
  The lengths are worked out in "Fixings and assembly" in
  `artifacts/sail-lamp/README.md`; the deck bolts are M3 x 14, their heads
  seating 31 mm up in bores 30.5 mm high.
- In the base, after test T3 and with the parts in hand (the rest of the base
  was decided on 2026-12-30, section 5.2 part 4): the fuse holder; the earth
  bond to the supply's case; the vents; the aluminium plate and how it and the
  supply are held; the connector in the mast wires; whether the deck bolts tap
  the lid or go into heat-set inserts; and the real sizes of the gland, the
  potentiometer and the controller board. By calculation, a 3 mm plate must be
  about 53 mm wide at the supply's ends, or bevelled, to clear the chamfer
  inside the hull. If T3 fails, the hull is redrawn for the squarer fallback
  supply; the deck's plinth and holes carry over.
- Whether to move the stern posts outboard, to about 19.5 mm either side. They
  stand 14 mm either side, in line with the fittings: by calculation a 6.5 mm
  mains lead overlaps the starboard post by 2.25 mm, 18.4 mm in from the
  transom's inner face, so its sheath must end at the gland and the three cores
  go round the post; the port post stands behind the potentiometer. Moving them
  rebuilds the hull and the deck, so it is decided with the gland and the fuse
  holder in hand.
- How the waterline is made: two filaments (the hull is already two bodies,
  cut at the waterline) or paint. Both bodies are white for now.
- Whether a small USB socket in the hull is worth adding, so that new
  effects can be loaded without unbolting the deck.
- Connector or solder at each strip feed; wire gauges.
- Which row of the grid is the top, set to match the repo's effects.

## 8. The owner's decisions and the designer's calls

Two proposals were put to the owner and not answered separately. The owner
then approved the design as a whole, so both stand as written (assumptions
30 and 31):

- **Turning the lamp off and dimming it.** The pattern knob's first position
  is "off": the lights go dark and the supply stays powered. There is no
  mains switch and no brightness control; brightness is fixed when the
  firmware is built, and the lamp is isolated at the wall. A mains switch
  or a second knob would have to go on the transom, which is already full,
  so either would change the stern.
- **The deck's bolts.** The owner asked for M3 bolts under the deck so that
  they are invisible. For the bolts that hold the deck to the hull, the
  designer has read that as bolts put in from the underside of the hull.

The owner chose the one-piece hat and agreed that nothing but its weight
holds it down (2026-12-27). The owner also decided that the deck lifts off
to reach the electronics and is bolted to the hull, and that the fixings are
M3 bolts kept out of sight under the deck. These were decided by the
designer:

- The mast is not printed in one piece with the deck, which the owner
  wondered about; it cannot be (section 5.2). The plinth is printed onto
  the deck lid, the boom and frame are fixed to it, and a connector in the
  mast wires lets the whole assembly unplug from the hull.
- The mast is held to the deck by one M3 bolt from underneath into its
  foot, with its foot rails seated along the top of the boom (section 5.2).
- The deck's own bolts come up from the underside of the hull, because that
  is the only place they can be reached without showing. Taking the deck
  off means lifting the hat off and turning the lamp over.

- The hat's seat is a boom with a groove round its top, on a plinth fixed
  to the deck. The owner asked for a seat that carries the hat's weight, is
  stable, looks good and lets the hat come off; the boom is the designer's
  answer and has not been confirmed in so many words.
- The lamp stands 311 mm above the deck, 8 mm of it the boom.
- The skin is 0.8 mm thick, the hat is 17.5 mm from face to face, and it
  clears the frame by 1.2 mm each side.
- The frame is one flat print 13.5 mm deep, open on one side, with the strip
  on a step that opens to that side.
- The battens and headboard are black colour changes by layer. The black
  mast shows through the clear skin as a dark stripe.
- Materials (owner, 2026-12-28): white PETG HF for the hull and deck, black
  PETG HF for the frame and the hat's bands, translucent clear PETG for the
  hat. The boom in black is the designer's call.
- One face shows the picture mirrored (assumption 22).

Builder's calls made while planning the build (2026-12-28) are listed in
`docs/superpowers/plans/2026-12-28-sail-lamp-sail-assembly.md`: square arm
tips 4 mm inside the outline, the mast 3 mm short of the hat's top, the
wire channel and strip steps cut from the open side with a notch through
the mast wall at each strip, a 30 mm tenon, self-tapping M3 bolts, the fits of the groove and the
slot, and colour changes set by layer height in the slicer (since 2026-12-30
the bands are cut into the hat's model as bodies of their own). That plan
covers the frame, the hat, the boom and the T1 pieces. The base was drawn
before test T3, at the owner's request, from its own plan
(`docs/superpowers/plans/2026-12-30-sail-lamp-base.md`); the firmware's plan
is still to be written.

A reviewer read an earlier version of this document as a builder would, and
three faults were corrected then. Two still apply:

- The logical grid had two hidden mast columns at 60/m and four at 144/m.
  One and three fit the real gap better, so the grids are 13 x 10 and
  31 x 10.
- The series resistor was placed both at the first pixel and on the
  controller board. It is on the board.

The third was a mast step too low to clear the bulwark; the plinth did
that job until the flat top removed the bulwark (section 5.8). This version, with the hat and the boom, has not been read by a
reviewer.

## 9. Assumptions

Numbers 3, 4, 18, 20, 21 and 23 were about loose panels and two shells; they
now carry the hat's equivalents.

| # | Assumption | Status | Cost if wrong |
|---|---|---|---|
| 1 | A tier 20 mm tall, lit from a strip on its floor, makes the skin on each face glow evenly enough to read as a row of cells | Untested (T1) | A thicker skin, or a diffusing film inside the hat |
| 2 | 60 LEDs/m gives acceptable blending | Untested (T1) | Switch to 144/m: 228 pixels, a 31 x 10 grid, more current, same joint count |
| 3 | A 0.8 mm skin diffuses well enough and lets enough light through | Untested (T1). The skin is now clear, not translucent white, so it is expected to diffuse less | Change the skin thickness, which is one slicer setting |
| 4 | The frame prints flat on its back with no supports, the wire channel, strip steps and wire grooves being open pockets | Untested (T1) | Chamfer whatever overhangs |
| 5 | Narrow 5 V RGB strip is available at the chosen density | Partly checked by web search, 2026-12-27; nothing bought. Found at 60 LEDs/m in 4, 5 and 6 mm widths; at 144 LEDs/m only at 7 mm, which fits the step | A wider step in a deeper frame and hat |
| 6 | The effects have no hard-coded 60 x 60 sizes that break at 13 x 10 | Partly checked: effects use the grid-size constants in 114 places; literals not audited | Per-effect fixes, or a shorter allow-list |
| 7 | Enough of the effects still read at 10 rows to be worth it | Untested (T2) | Lamp falls back to simple gradients and ripples; finer rows would need a redesign |
| 8 | Teensy 4.0 with FastLED drives 92-228 pixels from one pin through a 74AHCT125 | Standard practice, not tested here | Different pin or driver; small firmware change |
| 9 | The bed takes a 230 x 307.7 mm frame lying flat, and the printer's height takes a 302 mm hat with colour changes by layer | From research notes, not tested | Shorten the tenon, close up the tier pitch a little, or split the frame at an arm |
| 10 | Strip heat is not a problem in PETG HF | Owner's experience with a 400-LED PETG HF wall lamp; not measured on this design | Lower the brightness |
| 11 | The lamp is lit on both faces through a one-piece hat | Decided by the owner (2026-12-27): the lamp can be seen from either side, and the sail is one piece put on like a hat | Loose panels in a two-shell frame, as first designed |
| 12 | A slim supply rated on a 380 mm square aluminium plate stays cool on a base-sized plate at about a third of its rating or less | Designer's judgement; untested (T3) | LRS-100-5 in a squarer base of about 150 x 115 x 45 mm |
| 13 | Diodes at the foot of each tier do not show as bright spots through the skin from a normal seated view of a desk lamp | Untested (T1); the arithmetic says they come into view over the band from about 8 degrees above level on the frame's open side. Both angles in this row were worked out for the 9.5 mm seat (section 5.3) and have not been recalculated for 11 mm | A dark band 2 mm taller (hidden up to about 20 degrees), a 4 mm step in a taller arm, or a thicker skin |
| 14 | "Rotate the sail slightly" means a turn of about 12 degrees about the mast, relative to the hull | Confirmed by the owner (2026-12-27) | A different angle is one parameter; a lean (raked mast) instead would change the boom and the bed fit |
| 15 | "Base the design on" sailing yachts means the hull takes their proportions and lines (deck outline, raked stem, counter and leaning transom, sheer, waterline) while the sail stays as designed | Confirmed by the owner: just the base (2026-12-27) | Reworking the sail towards a yacht rig is a separate redesign |
| 16 | A fixed mains lead through a gland, with a fuse inside, is acceptable in place of a plug-in inlet | Confirmed by the owner: fixed cord (2026-12-27) | A wider, upright transom about 60 mm across that takes a fused inlet, which looks less like a yacht |
| 17 | The hull prints upright with no supports when its stem and counter rise at 45 degrees | Untested | Steepen the ends, or print the hull in two halves split along the keel line |
| 18 | The hat prints standing up, 302 mm tall on a footprint of 238 x 17.5 mm, with no supports | The owner is confident ("the print will be fine"); not printed | Print it in two halves flat on the bed and join them down the edge, which adds a seam and needs stiffening ribs, or thicken the skin |
| 19 | Each face is bright enough with the light shared between two faces and the edge | Untested (T1); the designer's rough guess is about half a one-sided lamp's brightness | Raise the brightness in firmware (the supply has the headroom), or use the denser strip |
| 20 | The hat stands in the boom's groove by its own weight, without rocking, and lifts off easily | The owner agreed that only its weight holds it (2026-12-27); the fit is untested (T1) | A deeper groove, or a light catch |
| 21 | Dark bands printed into a 0.8 mm skin are dark enough with light behind them | Untested (T1); a black arm now stands behind each band, which helps | A darker filament, or more passes in the band's layers |
| 22 | One face showing the picture mirrored is acceptable | Not raised with the owner as a question; stated on the design page | Nothing fixes it in a lamp lit by one set of pixels; effects that depend on left and right would be left off the allow-list |
| 23 | The return wire stays in the groove in the arm's open-side face | Untested (T1) | A dab of glue |
| 24 | Light passing between tiers through the 1.2 mm gap does not blur the bands too much | Untested (T1) | Less clearance, or a thin flexible fin along each arm |
| 25 | The top of the hat closes without supports: about the top 15 mm of the outline leans past 45 degrees, closing as short bridges between the two faces, and ends in a flat cap about 14 x 9.5 mm | Untested | Leave a small hole closed by a printed cap, or blunt the peak |
| 26 | Fine horizontal layer lines on the lit faces are acceptable in place of the flat-on-the-bed finish | Told to the owner as the cost of the hat before they chose it; not seen on a print | The hat in two halves printed flat on the bed |
| 27 | A boom on a 176 mm plinth holds the frame and hat steady when the lamp is knocked or moved | Designer's judgement; untested | A longer plinth, or pegs from the boom into the deck |
| 28 | A deck lid 266.5 x 74.6 mm with the plinth printed on it stays flat enough to seat on its four posts, and four M3 bolts from under the hull hold it and the mast firmly | Untested | Ribs under the lid, or more bolts |
| 29 | One M3 bolt into the foot of the mast, with the foot rails seated on the boom, holds the frame steady and still lets it come out | Untested | A second bolt through the side of the plinth, or glue and a frame that stays on the deck |
| 30 | "Off" as the pattern knob's first position is enough; the lamp needs no mains switch and no brightness control | Proposed three times and not answered separately; the owner approved the design with it written in (2026-12-28) | A switch or a second knob on the transom, which changes the stern |
| 31 | "M3 bolts under the deck so are invisible" covers the deck-to-hull bolts, which therefore go in from the underside of the hull | Designer's reading, put to the owner and not answered separately; the owner approved the design with it written in (2026-12-28) | Screws down through the deck into bosses in the hull, which show on the deck |
| 32 | Black arms leave each tier bright and even enough, though they absorb light that white arms would have bounced back | The owner's choice of material (2026-12-28); untested (T1) | Turn the brightness up (the supply has the headroom), line the arms' faces with white tape or paint, or print the frame in white |
| 33 | A clear skin with black bands looks right lit and unlit: its layer lines scatter enough light, and what shows through of the frame, strips and wires is acceptable | The owner's choice of material (2026-12-28); untested (T1) | A thicker skin, black wires and a cover over the channel, or a translucent white hat |
| 34 | Black PETG HF and translucent clear PETG bond cleanly within one print | Not tested; both are PETG. The H2C prints each from its own nozzle, so the colour changes need no purge (owner, 2026-12-28) | Bands in a dark filament of the same PETG as the hat |
| 35 | Slab sides with one lean and a chamfered bottom edge read as "curved and sleek"; the curve is in the deck outline and the sheer | Designer's judgement; the design page drew a four-point section | A second, steeper lean below 6 mm, or a softer chamfer |
| 36 | A 2.0 mm wall is stiff enough for a 290 mm hull in PETG HF | Untested | 2.4 mm, which leaves the supply about 0.4 mm a side |
| 37 | Four posts hold a 4 mm lid flat and steady under the sail | Untested | Two more rests amidships beside the supply, or ribs under the lid |
| 38 | An M3 bolt tapping 3 mm of PETG holds the lid | Untested | Heat-set inserts: one diameter in `spec.json` |
| 39 | The frame's end with the mast bolt is the sail's forward end, so the frame's open side faces starboard | Builder's call | Mirror `bolt_u` and `wire_off` in the deck |
| 40 | A PG7 gland, a 16 mm potentiometer with an M7 bush and a 44 x 28 mm board are what the owner will fit | The owner gave the potentiometer's hole as 7 mm (2026-12-30). The rest are builder's defaults; the owner was asked and has not yet answered | Change the numbers in `spec.json` and rebuild the hull |
| 41 | The owner wants the hull and deck drawn before test T3, accepting a redraw of the hull if T3 fails | Inferred from the owner's request (2026-12-30) | Nothing is lost but the hull's outline |
| 42 | "One Fusion document" means the five parts as placed solid bodies, one component for each part (the owner asked for the components), with no parameters or drawing history in that document; each part stays editable in its own document | Builder's reading (2026-12-30) | Rebuild the parts inside one document, with all their parameters together |
| 43 | The supply is the size its datasheet gives, 167 x 55 x 26 mm, with nothing proud at its lower corners; the calculated side clearance of 0.79 mm depends on it | Not checked on a real supply | A thinner wall or a wider hull, and the hull rebuilt |
| 44 | "Two wire runs" means one groove on each of a tier's two arms, aft and forward of the mast | Inferred from the owner's words (2026-12-30); stated to the owner with the design, which they approved without correcting it (2026-12-30) | A second groove in each arm, which needs an arm taller again |
| 45 | The wires that run back along an arm fit a groove 2.0 x 2.5 mm: one or two wires up to about 1.2 mm across their insulation | Not checked; no wire chosen | Change the groove's size; a taller groove needs a taller arm and band |
| 46 | A 7 mm black band on the hat hides the groove and its wire from the open side | Untested (T1) | Black wire, or a wider band |
| 47 | The owner's strip lies flat in an 11 mm seat | The owner's figure (2026-12-30); the strip itself is not measured here | Change `step_w`; the frame, hat, boom and deck follow |
| 48 | "Flatten the top of the hull" means the whole rim at one height, level with the deck, with no bulwark; not a flat rim standing above the deck | The designer's reading of the owner's words (2027-01-01); not yet confirmed | A rim a few millimetres above the deck needs a new figure for its height and the hull rebuilt; the boom must still clear it |
| 49 | A bow that ends in a flat 8.7 mm wide at deck level, 6.5 mm short of the old point, is acceptable | The designer's call; the owner has seen only the pictures sent on 2027-01-01 | Redraw the stem about 4.5 mm further forward to keep a point: the forward board pillars then need moving inward, and the hull and deck are rebuilt |
| 50 | With no bulwark, the deck's seam showing on top is acceptable | The designer's call; not yet seen by the owner | A lip on the lid that covers the rim, or a rim standing above the deck |
| 51 | The printer holds the lid and the hull's opening closely enough for a 0.1 mm gap on a leaning edge: within about 0.1 mm a side, the lid seats on its posts; beyond that it stands proud by about ten times the excess | The owner's figure (2027-01-01); untested, nothing printed. The lid's underside is its first layer, where a print spreads most | Ease the edge by hand, or raise `lid_fit` and rebuild the deck |
| 52 | "The same angle as the hull" on each edge does not include the stern, where the hull's wall leans over the opening | The designer's reading; stated to the owner with the build (2027-01-01), not yet confirmed | A stern edge that follows the transom, and a lid that goes in tilted |
| 53 | "Nothing should be flush" is met by giving each part one face to stand on, where the two touch, and 0.1 mm or more everywhere else; the owner does not want a gap drawn under a part that a bolt or its own weight would close | The designer's reading of the owner's words (2027-01-01); stated to the owner with the build, not yet confirmed | Draw 0.1 mm at those four faces too: the plinth, the posts or the groove 0.1 mm lower, and the deck, hull or boom rebuilt. The printed lamp would sit the same |
| 54 | 0.3 mm under the tenon's foot is enough for the plinth, the boom and the tenon each to be 0.1 mm out, and a mast bolt across that gap clamps the frame's rails onto the boom without cracking the tenon | Untested; nothing printed | Lengthen or shorten `tenon_l`; the frame is rebuilt |
| 55 | The owner's rule is about printed parts that join each other, not the holes for bought parts: the dial's hole stays 7.0 mm (the owner's size) and the gland's 12.5 mm | The designer's reading (2027-01-01); printed holes usually come out under size | Make them 7.2 and 12.7 mm (`dial_hole_d`, `cord_hole_d`) and rebuild the hull, or run a drill through |
