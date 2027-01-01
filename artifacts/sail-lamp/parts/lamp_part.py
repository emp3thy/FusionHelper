

# ---- the whole lamp ------------------------------------------------------
# Every part brought into one document and put where it goes. Nothing is
# drawn here: each part's bodies come from the SMT file tools/export_smt.py
# wrote from that part's own document and are moved by PLACES
# (lamp_geom.place). Each part is a component of its own, its bodies kept in
# one base feature, so the document has no parameters. The bodies are what is
# moved: every component stays at the origin, so nothing hangs on a position
# or a joint. To change a part, change it in its own build and assemble the
# lamp again.

SMT_DIR = ""                 # the folder of the SMT files; session.py fills it in when it sends the script
VOLUME_REL = 5e-4
HEIGHT_TOL_MM = 0.05
BESIDE_MM = 3.0              # from a bolt's axis, past its hole and still within the post, tenon or plinth
SAME_MM = 0.02               # two boxes this close are the same body's
BLACK = ("Fusion Appearance Library", "Plastic - Matte (Black)", "sail_lamp_black")
CLEAR = ("Fusion Appearance Library", "Polycarbonate (Clear)", "sail_lamp_clear")


def box_mm(body):
    bb = body.boundingBox
    return [10 * v for p in (bb.minPoint, bb.maxPoint) for v in (p.x, p.y, p.z)]


def low_mm(body):
    return 10 * body.boundingBox.minPoint.z


def high_mm(body):
    return 10 * body.boundingBox.maxPoint.z


def the_one(bodies, fits, what):
    found = [b for b in bodies if fits(b)]
    if len(found) != 1:
        raise RuntimeError("%d bodies are %s, want 1" % (len(found), what))
    return found[0]


def placed_copies(tbm, part):
    """The part's bodies from its file, moved to where they go, as
    [(name, colour, temporary body)]. They are told apart as they print, by
    how far up each begins."""
    solids = tbm.createFromFile("%s/%s.smt" % (SMT_DIR, part))
    if not solids:
        raise RuntimeError("Fusion cannot read %s.smt" % part)
    rows = [row for row in BODIES if row[0] == part]
    if solids.count != len(rows):
        raise RuntimeError("%s.smt holds %d bodies, want %d" % (part, solids.count, len(rows)))
    move = adsk.core.Matrix3D.create()
    cells = [c for row in PLACES[part] for c in (row[0], row[1], row[2], 0.1 * row[3])]
    if not move.setWithArray(cells + [0.0, 0.0, 0.0, 1.0]):
        raise RuntimeError("%s: the move was not accepted" % part)
    named = [(name, colour, the_one(solids, lambda b: abs(low_mm(b) - z0) < HEIGHT_TOL_MM,
                                    "%s, from %.2f mm in %s.smt" % (name, z0, part)))
             for _part, name, z0, colour in rows]
    for name, _colour, solid in named:
        if not tbm.transform(solid, move):
            raise RuntimeError("%s was not moved" % name)
    return named


def add_component(ctx, part, copies, paint):
    """One part's bodies, placed, in a component of its own; then each one's
    name and colour. A name given while the base feature is open is lost when
    it closes, so each body is found again by its box."""
    comp = ctx.root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component
    comp.name = part
    base = comp.features.baseFeatures.add()
    base.name = "%s_placed" % part
    base.startEdit()
    for name, _colour, solid in copies:
        adsk.doEvents()
        if not comp.bRepBodies.add(solid, base):
            raise RuntimeError("%s was not added" % name)
    base.finishEdit()
    expect_healthy(ctx)
    made = list(comp.bRepBodies)
    if len(made) != len(copies):
        raise RuntimeError("component %s holds %d bodies, want %d" % (part, len(made), len(copies)))
    for name, colour, solid in copies:
        want = box_mm(solid)
        body = the_one(made, lambda b: max(abs(p - q) for p, q in zip(box_mm(b), want)) < SAME_MM,
                       "where %s was put" % name)
        body.name = name
        if paint[colour]:
            body.appearance = paint[colour]
        adsk.doEvents()


def assemble(ctx):
    """Every part in its component. Gives back {name: body}, each body as the
    whole lamp sees it."""
    tbm = adsk.fusion.TemporaryBRepManager.get()
    paint = {"white": appearance(ctx, *WHITE), "black": appearance(ctx, *BLACK), "clear": appearance(ctx, *CLEAR)}
    for part in PLACES:
        adsk.doEvents()
        add_component(ctx, part, placed_copies(tbm, part), paint)
    lamp = dict((b.name, b) for occ in ctx.root.allOccurrences for b in occ.bRepBodies)
    if len(lamp) != len(BODIES):
        raise RuntimeError("the components hold %d bodies, want %d" % (len(lamp), len(BODIES)))
    return lamp


def check_components(ctx):
    """One component for each part and no other, each at the origin and
    holding exactly its own bodies, and no body outside them."""
    if ctx.root.bRepBodies.count:
        raise RuntimeError("the top level holds %d bodies, want none" % ctx.root.bRepBodies.count)
    held = {}
    for occ in ctx.root.allOccurrences:
        name = occ.component.name
        if name in held:
            raise RuntimeError("two components are named %s" % name)
        if not occ.transform2.isEqualTo(adsk.core.Matrix3D.create()):
            raise RuntimeError("component %s is not at the origin" % name)
        held[name] = sorted(b.name for b in occ.component.bRepBodies)
    if held != dict((part, sorted(names)) for part, names in COMPONENTS.items()):
        raise RuntimeError("the components hold %s, want %s" % (held, COMPONENTS))
    counts = dict((part, len(held[part])) for part in COMPONENTS)
    print("FH components: %s; bodies at the top level: 0" % json.dumps(counts))
    return counts


def check_apart(ctx, lamp):
    """The least distance between two bodies that pass close without meeting,
    and where it is. `most` is given where the two are meant to lie close."""
    got = {}
    for one, other, least, most in APART:
        found = ctx.app.measureManager.measureMinimumDistance(lamp[one], lamp[other])
        gap = 10 * found.value
        ends = [[round(10 * v, 2) for v in (p.x, p.y, p.z)] for p in (found.positionOne, found.positionTwo)]
        print("FH %s to %s: %.3f mm, from %s to %s (at least %g, at most %s)"
              % (one, other, gap, ends[0], ends[1], least, most))
        if gap < least:
            raise RuntimeError("%s is %.3f mm from %s, under %g" % (one, gap, other, least))
        if most is not None and gap > most:
            raise RuntimeError("%s is %.3f mm from %s, over %g" % (one, gap, other, most))
        got["%s_to_%s" % (one, other)] = round(gap, 3)
    return got


def check_volumes(lamp):
    """Each part, and each piece of the hull, against what its own build
    reported."""
    sizes = dict((name, fine_mm3(body)) for name, body in lamp.items())
    parts = {}
    for part, name, _z0, _colour in BODIES:
        parts[part] = parts.get(part, 0.0) + sizes[name]
    for part, want in EXPECT["volume_mm3"].items():
        expect_close(part, parts[part], want, VOLUME_REL)
    for name, want in EXPECT["pieces_mm3"].items():
        expect_close(name, sizes[name], want, VOLUME_REL)
    return parts


def check_size(lamp):
    boxes = [box_mm(b) for b in lamp.values()]
    low = [min(b[k] for b in boxes) for k in (0, 1, 2)]
    size = [max(b[k + 3] for b in boxes) - low[k] for k in (0, 1, 2)]
    expect_each("lamp bbox", size, EXPECT["bbox_mm"], 0.2)
    expect_each("lamp stands on the bed, stern at nought", (low[0], low[2]), (0.0, 0.0), HEIGHT_TOL_MM)
    return size


def check_seats(lamp):
    """How high each part stands, and how high what it stands on is."""
    got = {}
    for what, part, end, want in HEIGHTS:
        mine = [lamp[row[1]] for row in BODIES if row[0] == part]
        got[what] = min(low_mm(b) for b in mine) if end == "low" else max(high_mm(b) for b in mine)
        expect_each(what, [got[what]], [want], HEIGHT_TOL_MM)
    for what, name, x, y, start, want in SEATS:
        got[what] = start - wall_along(lamp[name], (x, y, start), (0, 0, -1))[0]
        expect_each(what, [got[what]], [want], HEIGHT_TOL_MM)
    return dict((what, round(v, 3)) for what, v in got.items())


def check_bolts(lamp):
    """Every bolt's hole runs on from one part into the next: 1 mm below and
    1 mm above where the two meet, the axis is empty and BESIDE_MM to one
    side of it there is material. A deck or hull with its posts in the old
    place fails here, and so does a sail turned the wrong way."""
    outside = adsk.fusion.PointContainment.PointOutsidePointContainment
    inside = adsk.fusion.PointContainment.PointInsidePointContainment
    for below, above, x, y, z in BOLTS:
        for name, at in ((below, z - 1), (above, z + 1)):
            for dx, want, what in ((0.0, outside, "empty"), (BESIDE_MM, inside, "solid")):
                p = adsk.core.Point3D.create(0.1 * (x + dx), 0.1 * y, 0.1 * at)
                if lamp[name].pointContainment(p) != want:
                    raise RuntimeError("%s at (%.2f, %.2f, %.2f) mm is not %s" % (name, x + dx, y, at, what))
        print("FH bolt (%.2f, %.2f): the hole runs on from %s into %s at %.0f mm" % (x, y, below, above, z))
    return len(BOLTS)


def overlaps(ctx, lamp):
    """Every pair of bodies that share space, with the volume, the middle and
    the size of what they share. The verification stub makes the same check
    but lists only the first few. Bodies that only touch are left out."""
    every = adsk.core.ObjectCollection.create()
    for body in lamp.values():  # fusionhelper: allow R11 — collection add, not a document mutation
        every.add(body)
    inp = ctx.des.createInterferenceInput(every)
    inp.areCoincidentFacesIncluded = False
    found = []
    for hit in ctx.des.analyzeInterference(inp):
        shared = hit.interferenceBody
        b = box_mm(shared)
        found.append({"pair": sorted((hit.entityOne.name, hit.entityTwo.name)), "mm3": round(mm3(shared), 4),
                      "at_mm": [round((b[k] + b[k + 3]) / 2, 2) for k in (0, 1, 2)],
                      "size_mm": [round(b[k + 3] - b[k], 3) for k in (0, 1, 2)]})
    found.sort(key=lambda row: -row["mm3"])
    for row in found:
        print("FH overlap " + json.dumps(row))
    print("FH overlaps: %d of %d pairs" % (len(found), len(lamp) * (len(lamp) - 1) // 2))
    return found


def run(_context: str):
    app = adsk.core.Application.get()
    if not SMT_DIR:
        raise RuntimeError("SMT_DIR is empty: send this script with tools/session.py run")
    ctx = BuildCtx(app)
    if ctx.root.occurrences.count:
        raise RuntimeError("document already holds components; document not clean")
    add_params(ctx, PARAMS)              # none, but it refuses a document that holds geometry
    lamp = assemble(ctx)
    components = check_components(ctx)
    parts = check_volumes(lamp)
    size = check_size(lamp)
    seats = check_seats(lamp)
    joined = check_bolts(lamp)
    gaps = check_apart(ctx, lamp)
    found = overlaps(ctx, lamp)
    expect_healthy(ctx)
    report(NAME, bodies=len(lamp), components=components, gaps_mm=gaps, bbox_mm=[round(v, 2) for v in size],
           volume_mm3=dict((part, round(v, 1)) for part, v in parts.items()),
           heights_mm=seats, bolts_in_line=joined, overlaps=len(found),
           pairs_tested=len(lamp) * (len(lamp) - 1) // 2)
