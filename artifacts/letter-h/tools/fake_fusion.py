"""A stand-in for the slice of the Fusion API that letter_h_author.py uses.

It exists because the script was written where no Fusion was available.
Running the real author script against this proves its BOOKKEEPING: the
expressions handed to the kit, profile counts, which body each cut and join
touches, the closed-form volumes, the face-area test, body counts. It proves
nothing about Fusion itself: whether a fillet or chamfer solves, which way a
feature extrudes, stub gaps, timeline health. Only a live run answers those.

Model: every body is a stack of horizontal slabs, each a shapely cross
section over a z range. All sketch planes are parallel to XY. Units are cm,
as in the API. Behaviour the script relies on is copied from what the repo
measured live (a distance dimension is unsigned and keeps its side of the
origin; a cut that removes nothing is an error; sketch regions are the
faces of the arrangement of its curves).
"""
import math
import re
import sys
import types

from shapely.geometry import LineString, MultiPolygon, Polygon
from shapely.ops import polygonize, unary_union

EPS = 1e-7
ARC_STEP = math.radians(0.5)
SHORT = 0.03            # cm; boundary pieces shorter than this belong to arcs


class Point3D:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z

    @staticmethod
    def create(x=0.0, y=0.0, z=0.0):
        return Point3D(x, y, z)


class ValueInput:
    def __init__(self, expr):
        self.expr = expr

    @staticmethod
    def createByString(expr):
        return ValueInput(expr)

    @staticmethod
    def createByReal(_value):
        raise RuntimeError("R1: createByReal is never used")


class ObjectCollection:
    def __init__(self):
        self._items = []

    @staticmethod
    def create():
        return ObjectCollection()

    def add(self, item):
        self._items.append(item)

    @property
    def count(self):
        return len(self._items)

    def item(self, i):
        return self._items[i]

    def __iter__(self):
        return iter(self._items)


class Listing(ObjectCollection):
    def __init__(self, items=()):
        self._items = list(items)


class Color:
    def __init__(self, *rgba):
        self.rgba = rgba

    @staticmethod
    def create(r, g, b, a):
        return Color(r, g, b, a)


class ColorProperty:
    @staticmethod
    def cast(obj):
        return obj


class Plane:
    def __init__(self, normal):
        self.normal = normal

    @staticmethod
    def cast(obj):
        return obj if isinstance(obj, Plane) else None


class Named:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def polys_of(geom):
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    return [g for g in getattr(geom, "geoms", []) if isinstance(g, Polygon)]


def clean(geom):
    return MultiPolygon([p for p in polys_of(geom.buffer(0)) if p.area > 1e-10])


def boundary_runs(ring):
    """Split a closed boundary into edges the way a CAD kernel sees them:
    straight runs and arcs. Long pieces are lines; chains of short pieces
    are arcs, broken where the curvature changes sign or a corner is sharp."""
    pts = list(ring.coords)[:-1]
    n = len(pts)
    if n < 3:
        return 0
    seg = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        seg.append((b[0] - a[0], b[1] - a[1], math.hypot(b[0] - a[0], b[1] - a[1])))
    breaks = 0
    for i in range(n):
        p, q = seg[i - 1], seg[i]
        turn = math.atan2(p[0] * q[1] - p[1] * q[0], p[0] * q[0] + p[1] * q[1])
        p_arc, q_arc = p[2] < SHORT, q[2] < SHORT
        if p_arc != q_arc:
            breaks += 1                     # line meets arc
        elif not p_arc:
            if abs(turn) > math.radians(1):
                breaks += 1                 # corner between two lines
        else:
            r = seg[i - 2]
            prev = math.atan2(r[0] * p[1] - r[1] * p[0], r[0] * p[0] + r[1] * p[1])
            if abs(turn) > math.radians(20) or (prev * turn < 0 and r[2] < SHORT):
                breaks += 1                 # sharp corner or an S bend
    return max(breaks, 1)


class Body:
    def __init__(self, doc, slabs, name="Body"):
        self.doc, self.slabs, self.name, self.appearance = doc, slabs, name, None

    def _norm(self):
        self.slabs = sorted([[a, b, clean(g)] for a, b, g in self.slabs
                             if b - a > EPS and not g.is_empty], key=lambda s: s[0])
        self.slabs = [s for s in self.slabs if not s[2].is_empty]

    @property
    def volume(self):
        return sum((b - a) * g.area for a, b, g in self.slabs)

    @property
    def boundingBox(self):
        xs0, ys0, xs1, ys1 = zip(*[g.bounds for _, _, g in self.slabs])
        return Named(minPoint=Point3D(min(xs0), min(ys0), self.slabs[0][0]),
                     maxPoint=Point3D(max(xs1), max(ys1), self.slabs[-1][1]))

    def _split(self, z):
        out = []
        for a, b, g in self.slabs:
            if a + EPS < z < b - EPS:
                out += [[a, z, g], [z, b, g]]
            else:
                out.append([a, b, g])
        self.slabs = out

    def boolean(self, poly, zlo, zhi, add):
        """Cut or add the prism poly x [zlo, zhi]. Returns the volume change."""
        v0 = self.volume
        self._split(zlo)
        self._split(zhi)
        if add:
            cuts = sorted({zlo, zhi} | {z for s in self.slabs for z in s[:2]
                                        if zlo - EPS <= z <= zhi + EPS})
            have = [(a, b) for a, b, _ in self.slabs]
            for a, b in zip(cuts, cuts[1:]):
                if not any(abs(a - x) < EPS and abs(b - y) < EPS for x, y in have):
                    self.slabs.append([a, b, MultiPolygon()])
        for s in self.slabs:
            if s[0] >= zlo - EPS and s[1] <= zhi + EPS:
                s[2] = s[2].union(poly) if add else s[2].difference(poly)
        self._norm()
        return self.volume - v0

    def touches(self, poly, zlo, zhi):
        for a, b, g in self.slabs:
            if a <= zhi + EPS and b >= zlo - EPS and g.buffer(1e-6).intersects(poly):
                return True
        return False

    @property
    def faces(self):
        """Flat faces only; that is all the script asks about."""
        out = []
        levels = sorted({z for s in self.slabs for z in s[:2]})
        for z in levels:
            below = unary_union([g for a, b, g in self.slabs if abs(b - z) < EPS] or [Polygon()])
            above = unary_union([g for a, b, g in self.slabs if abs(a - z) < EPS] or [Polygon()])
            for piece in polys_of(below.difference(above)) + polys_of(above.difference(below)):
                if piece.area > 1e-9:
                    x0, y0, x1, y1 = piece.bounds
                    inside = piece.representative_point()
                    out.append(Named(
                        area=piece.area, geometry=Plane(Point3D(0.0, 0.0, 1.0)),
                        pointOnFace=Point3D(inside.x, inside.y, z),
                        boundingBox=Named(minPoint=Point3D(x0, y0, z),
                                          maxPoint=Point3D(x1, y1, z))))
        return out

    @property
    def edges(self):
        out = []
        for a, b, g in self.slabs:
            for poly in polys_of(g):
                for ring in [poly.exterior] + list(poly.interiors):
                    simple = ring.simplify(1e-9)
                    count = boundary_runs(simple)
                    x0, y0, x1, y1 = ring.bounds
                    for z in (a, b):
                        for _ in range(count):
                            out.append(Named(
                                body=self, kind="rim", length=ring.length / count,
                                boundingBox=Named(minPoint=Point3D(x0, y0, z),
                                                  maxPoint=Point3D(x1, y1, z))))
                    corners = [p for p in simple.coords[:-1]] if count <= len(simple.coords) else []
                    if count < len(simple.coords) - 1:
                        corners = []            # rounded outline: no sharp vertical edges listed
                    for x, y in corners:
                        out.append(Named(
                            body=self, kind="vertical", length=b - a,
                            boundingBox=Named(minPoint=Point3D(x, y, a),
                                              maxPoint=Point3D(x, y, b))))
        return out


class Feature:
    def __init__(self, doc, name, before, made=()):
        self.doc, self.name, self._before = doc, name, before
        self.bodies = Listing(made)
        self.healthState = FeatureHealthStates.HealthyFeatureHealthState

    def deleteMe(self):
        self.doc.restore(self._before)
        self.doc.features.remove(self)


class Doc:
    def __init__(self):
        self.params, self.bodies, self.features, self.sketches = {}, [], [], []
        self.log = []

    def evaluate(self, expr):
        s = re.sub(r"(\d+(?:\.\d+)?)\s*mm\b", lambda m: "(%s*0.1)" % m.group(1), expr)
        s = re.sub(r"(\d+(?:\.\d+)?)\s*deg\b", lambda m: "(%s*%r)" % (m.group(1), math.pi / 180), s)
        names = {k: v.value for k, v in self.params.items()}
        names["abs"] = abs
        return float(eval(s, {"__builtins__": {}}, names))   # noqa: S307 - our own expressions

    def snapshot(self):
        return [(b, [list(s) for s in b.slabs]) for b in self.bodies]

    def restore(self, snap):
        self.bodies[:] = [b for b, _ in snap]
        for b, slabs in snap:
            b.slabs = [list(s) for s in slabs]


class SketchPoint:
    def __init__(self, x, y, fixed=False):
        self.x, self.y, self.isFixed, self.rect = x, y, fixed, None
        self.isFullyConstrained = False

    @property
    def geometry(self):
        return Point3D(self.x, self.y, 0.0)


class Curve:
    isFixed = False


class SketchLine(Curve):
    def __init__(self, a, b):
        self.startSketchPoint, self.endSketchPoint = a, b

    def coords(self):
        return [(self.startSketchPoint.x, self.startSketchPoint.y),
                (self.endSketchPoint.x, self.endSketchPoint.y)]


class SketchArc(Curve):
    def __init__(self, start, mid, end):
        (x1, y1), (x2, y2), (x3, y3) = (start.x, start.y), mid, (end.x, end.y)
        d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
        self.cx = ((x1 * x1 + y1 * y1) * (y2 - y3) + (x2 * x2 + y2 * y2) * (y3 - y1)
                   + (x3 * x3 + y3 * y3) * (y1 - y2)) / d
        self.cy = ((x1 * x1 + y1 * y1) * (x3 - x2) + (x2 * x2 + y2 * y2) * (x1 - x3)
                   + (x3 * x3 + y3 * y3) * (x2 - x1)) / d
        self.r = math.hypot(x1 - self.cx, y1 - self.cy)
        a0 = math.atan2(y1 - self.cy, x1 - self.cx)
        am = (math.atan2(y2 - self.cy, x2 - self.cx) - a0) % (2 * math.pi)
        sweep = (math.atan2(y3 - self.cy, x3 - self.cx) - a0) % (2 * math.pi)
        if am > sweep:
            sweep -= 2 * math.pi
        self.a0, self.sweep = a0, sweep
        # Fusion stores arcs counter-clockwise, so the "start" of a clockwise
        # arc is the point the caller gave last.
        self.startSketchPoint, self.endSketchPoint = (start, end) if sweep > 0 else (end, start)

    def coords(self):
        n = max(2, int(abs(self.sweep) / ARC_STEP) + 1)
        pts = [(self.cx + self.r * math.cos(self.a0 + self.sweep * k / n),
                self.cy + self.r * math.sin(self.a0 + self.sweep * k / n)) for k in range(n + 1)]
        first, last = (self.startSketchPoint, self.endSketchPoint) if self.sweep > 0 else \
            (self.endSketchPoint, self.startSketchPoint)
        pts[0], pts[-1] = (first.x, first.y), (last.x, last.y)
        return pts


class Profile:
    def __init__(self, sketch, poly):
        self.sketch, self.poly = sketch, poly
        self.profileLoops = Named(count=1 + len(poly.interiors))

    def areaProperties(self):
        return Named(area=self.poly.area)


class Dimension:
    def __init__(self, sketch, a, b, orient):
        self.sketch, self.a, self.b, self.orient = sketch, a, b, orient
        self.parameter = self

    @property
    def expression(self):
        return self._expr

    @expression.setter
    def expression(self, expr):
        self._expr = expr
        value = self.sketch.doc.evaluate(expr)
        if value < 0:
            raise RuntimeError("distance dimension evaluates negative: " + expr)
        horizontal = self.orient == DimensionOrientations.HorizontalDimensionOrientation
        axis = "x" if horizontal else "y"
        origin = self.sketch.originPoint
        if self.a is origin or self.b is origin:
            p = self.b if self.a is origin else self.a
            cur = getattr(p, axis)
            delta = (value if cur >= 0 else -value) - cur     # unsigned: keeps its side
            rect = p.rect
            for q in rect.points:
                setattr(q, axis, getattr(q, axis) + delta)
        else:
            rect = self.a.rect
            base = getattr(rect.points[0], axis)
            for q in rect.points:
                if abs(getattr(q, axis) - base) > EPS:
                    setattr(q, axis, base + value)
        rect.dims += 1


class Sketch:
    def __init__(self, doc, plane):
        self.doc, self.z, self.name = doc, plane.z, ""
        self.isComputeDeferred = False
        self.originPoint = SketchPoint(0.0, 0.0, True)
        self.curves, self.points, self.rects = [], [self.originPoint], []
        sketch = self

        def point(p):
            if isinstance(p, SketchPoint):
                return p
            q = SketchPoint(p.x, p.y)
            sketch.points.append(q)
            return q

        class Lines:
            def addByTwoPoints(self, a, b):
                ln = SketchLine(point(a), point(b))
                sketch.curves.append(ln)
                return ln

            def addTwoPointRectangle(self, p1, p2):
                pts = [point(Point3D(x, y, 0)) for x, y in
                       ((p1.x, p1.y), (p2.x, p1.y), (p2.x, p2.y), (p1.x, p2.y))]
                rect = Named(points=pts, dims=0)
                for p in pts:
                    p.rect = rect
                sketch.rects.append(rect)
                made = [SketchLine(pts[i], pts[(i + 1) % 4]) for i in range(4)]
                sketch.curves.extend(made)
                return Listing(made)

        class Arcs:
            def addByThreePoints(self, start, mid, end):
                arc = SketchArc(point(start), (mid.x, mid.y), point(end))
                sketch.curves.append(arc)
                return arc

        curves = Listing()
        curves._items = self.curves
        curves.sketchLines, curves.sketchArcs = Lines(), Arcs()
        self.sketchCurves = curves
        self.sketchPoints = Listing()
        self.sketchPoints._items = self.points
        self.geometricConstraints = Named(addHorizontal=lambda ln: None, addVertical=lambda ln: None)
        self.sketchDimensions = Named(
            addDistanceDimension=lambda a, b, orient, anchor: Dimension(sketch, a, b, orient))

    def modelToSketchSpace(self, p):
        if abs(p.z - self.z) > 1e-6:
            raise RuntimeError("%s: point at z %.4f is off the sketch plane z %.4f"
                               % (self.name, p.z, self.z))
        return Point3D(p.x, p.y, 0.0)

    def sketchToModelSpace(self, p):
        return Point3D(p.x, p.y, self.z)

    @property
    def isFullyConstrained(self):
        return all(r.dims >= 4 for r in self.rects) and all(
            c.isFixed for c in self.curves if not getattr(c.startSketchPoint, "rect", None))

    @property
    def profiles(self):
        lines = [LineString(c.coords()) for c in self.curves]
        faces = [p for p in polygonize(unary_union(lines)) if p.area > 1e-10]
        return Listing([Profile(self, p) for p in faces])


class ExtrudeInput:
    def __init__(self, profs, op):
        self.profs = list(profs) if isinstance(profs, ObjectCollection) else [profs]
        self.op, self.participantBodies, self.extent = op, None, None

    def setOneSideExtent(self, extent, direction, taper=None):
        if taper is not None:
            raise RuntimeError("taper is not modelled")
        self.extent = (extent.expr, direction)

    def setSymmetricExtent(self, *_):
        raise RuntimeError("symmetric extent is not modelled")


class Extrudes:
    def __init__(self, doc):
        self.doc = doc

    def createInput(self, profs, op):
        return ExtrudeInput(profs, op)

    def add(self, inp):
        doc = self.doc
        dist = doc.evaluate(inp.extent[0])
        z = inp.profs[0].sketch.z
        up = inp.extent[1] == ExtentDirections.PositiveExtentDirection
        zlo, zhi = (z, z + dist) if up else (z - dist, z)
        if zhi < zlo:
            zlo, zhi = zhi, zlo
        region = clean(unary_union([p.poly for p in inp.profs]))
        before = doc.snapshot()
        if inp.op == FeatureOperations.NewBodyFeatureOperation:
            made = [Body(doc, [[zlo, zhi, MultiPolygon([p])]]) for p in polys_of(region)]
            doc.bodies.extend(made)
            f = Feature(doc, "", before, made)
        else:
            targets = list(inp.participantBodies) if inp.participantBodies is not None else list(doc.bodies)
            add = inp.op == FeatureOperations.JoinFeatureOperation
            changed = 0.0
            for b in targets:
                if add and not b.touches(region, zlo, zhi):
                    continue
                changed += abs(b.boolean(region, zlo, zhi, add))
            if changed < 1e-12:
                raise RuntimeError("No target body found to cut or intersect!")
            doc.bodies[:] = [b for b in doc.bodies if b.slabs]
            f = Feature(doc, "", before)
        doc.features.append(f)
        return f


class Fillets:
    def __init__(self, doc):
        self.doc = doc

    def createInput(self):
        inp = Named(sets=[])
        inp.edgeSetInputs = Named(addConstantRadiusEdgeSet=lambda coll, value, chain: inp.sets.append((list(coll), value.expr)))
        return inp

    def add(self, inp):
        before = self.doc.snapshot()
        for edges, expr in inp.sets:
            r = self.doc.evaluate(expr)
            body = edges[0].body
            if any(e.body is not body or e.kind != "vertical" for e in edges):
                raise RuntimeError("fillet: only through-thickness edges of one body are modelled")
            if len(body.slabs) != 1:
                raise RuntimeError("fillet: body is not a single prism")
            g = body.slabs[0][2]
            g = g.buffer(-r, quad_segs=32).buffer(r, quad_segs=32)        # convex corners
            g = g.buffer(r, quad_segs=32).buffer(-r, quad_segs=32)        # concave corners
            body.slabs[0][2] = clean(g)
        f = Feature(self.doc, "", before)
        self.doc.features.append(f)
        return f


class Chamfers:
    SLICES = 24

    def __init__(self, doc):
        self.doc = doc

    def createInput2(self):
        inp = Named(sets=[])
        inp.chamferEdgeSets = Named(addEqualDistanceChamferEdgeSet=lambda coll, value, chain: inp.sets.append((list(coll), value.expr)))
        return inp

    def add(self, inp):
        before = self.doc.snapshot()
        for edges, expr in inp.sets:
            c = self.doc.evaluate(expr)
            body = edges[0].body
            if len(body.slabs) != 1:
                raise RuntimeError("chamfer: body is not a single prism")
            z0, z1, g = body.slabs[0]
            zs = {round(e.boundingBox.minPoint.z, 6) for e in edges}
            if zs != {round(z0, 6), round(z1, 6)}:
                raise RuntimeError("chamfer: expected the rims of both faces")
            slabs, n = [[z0 + c, z1 - c, g]], self.SLICES
            for i in range(n):
                inset = c - (i + 0.5) * c / n
                ring = clean(g.buffer(-inset, join_style=2, mitre_limit=10))
                slabs.append([z0 + i * c / n, z0 + (i + 1) * c / n, ring])
                slabs.append([z1 - (i + 1) * c / n, z1 - i * c / n, ring])
            body.slabs = slabs
            body._norm()
        f = Feature(self.doc, "", before)
        self.doc.features.append(f)
        return f


class FeatureOperations:
    JoinFeatureOperation, CutFeatureOperation, NewBodyFeatureOperation = 0, 1, 3


class DimensionOrientations:
    HorizontalDimensionOrientation, VerticalDimensionOrientation = 1, 2


class ExtentDirections:
    PositiveExtentDirection, NegativeExtentDirection = 0, 1


class FeatureHealthStates:
    HealthyFeatureHealthState, WarningFeatureHealthState, ErrorFeatureHealthState = 0, 1, 2


class DistanceExtentDefinition:
    @staticmethod
    def create(value):
        return value


class Design:
    @staticmethod
    def cast(product):
        return product


def install():
    """Put a fresh fake `adsk` in sys.modules and return its document."""
    doc = Doc()

    class Params:
        @property
        def count(self):
            return len(doc.params)

        def add(self, name, value, units, comment):
            if name in doc.params or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
                raise RuntimeError("bad or duplicate parameter name " + name)
            doc.params[name] = Named(name=name, expression=value.expr, value=doc.evaluate(value.expr),
                                     comment=comment)

        def itemByName(self, name):
            return doc.params.get(name)

    xy = Named(z=0.0, name="XY")

    class Planes:
        def createInput(self):
            return Named(setByOffset=lambda plane, value: setattr(self, "_pending", plane.z + doc.evaluate(value.expr)))

        def add(self, _pin):
            return Named(z=self._pending, name="")

    class Sketches:
        def add(self, plane):
            sk = Sketch(doc, plane)
            doc.sketches.append(sk)
            return sk

    bodies = Listing()
    bodies._items = doc.bodies
    root = Named(
        sketches=Sketches(), constructionPlanes=Planes(), xYConstructionPlane=xy,
        xConstructionAxis="x", yConstructionAxis="y", bRepBodies=bodies,
        features=Named(extrudeFeatures=Extrudes(doc), filletFeatures=Fillets(doc),
                       chamferFeatures=Chamfers(doc), rectangularPatternFeatures=None))
    painted = []

    def add_by_copy(base, name):
        ap = Named(name=name, appearanceProperties=Named(itemByName=lambda key: Named(value=None)))
        painted.append(ap)
        return ap

    design = Named(rootComponent=root, userParameters=Params(),
                   unitsManager=Named(evaluateExpression=lambda expr, units: doc.evaluate(expr)),
                   appearances=Named(addByCopy=add_by_copy,
                                     itemByName=lambda name: next((a for a in painted if a.name == name), None)))
    library = Named(name="Fusion Appearance Library",
                    appearances=Listing([Named(name="Plastic - Matte (White)")]))
    app = Named(activeProduct=design, materialLibraries=Listing([library]))
    doc.painted = painted

    adsk = types.ModuleType("adsk")
    core = types.ModuleType("adsk.core")
    fusion = types.ModuleType("adsk.fusion")
    core.Application = Named(get=lambda: app)
    for cls in (Point3D, ValueInput, ObjectCollection, Color, ColorProperty, Plane):
        setattr(core, cls.__name__, cls)
    for cls in (FeatureOperations, DimensionOrientations, ExtentDirections, FeatureHealthStates,
                DistanceExtentDefinition, Design):
        setattr(fusion, cls.__name__, cls)
    adsk.core, adsk.fusion, adsk.doEvents = core, fusion, lambda: None
    sys.modules.update({"adsk": adsk, "adsk.core": core, "adsk.fusion": fusion})
    return doc
