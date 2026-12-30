"""Read and write plain 3MF meshes, and turn a banded hat's bodies into the
two parts a slicer wants. No Fusion needed.

Fusion exports one mesh object per body, so a hat cut into its colours
arrives as band_01, sail_01, band_02 and so on. A slicer assigns a filament
per part, so `regroup` joins every sail_ body into <name>_clear and every
band_ body into <name>_black, in place, and leaves each where it was.

    python tools/threemf.py <bodies.3mf> <parts.3mf> <name>
"""
import re
import sys
import zipfile

MODEL = "3D/3dmodel.model"
TYPES = ('<?xml version="1.0" encoding="UTF-8"?>\n'
         '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
         '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
         '</Types>\n')
RELS = ('<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" '
        'Target="/3D/3dmodel.model" Id="rel0"/></Relationships>\n')


def read_objects(path):
    """[(name, vertices, triangles)] for every mesh object, in file order.
    Millimetres only, and no build item may be moved: this module does not
    apply transforms, so it refuses a file that has one."""
    with zipfile.ZipFile(path) as z:
        xml = z.read(MODEL).decode("utf-8")
    unit = re.search(r'<model[^>]*\bunit="(\w+)"', xml)
    if not unit or unit.group(1) != "millimeter":
        raise ValueError("%s is not in millimetres" % path)
    if re.search(r"<item[^>]*\btransform=", xml):
        raise ValueError("%s moves an object with a transform" % path)
    out = []
    for head, mesh in re.findall(r"<object\b([^>]*)>\s*<mesh>(.*?)</mesh>", xml, flags=re.S):
        name = re.search(r'\bname="([^"]*)"', head)
        verts = [tuple(float(v) for v in m) for m in re.findall(
            r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', mesh)]
        tris = [tuple(int(v) for v in m) for m in re.findall(
            r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', mesh)]
        out.append((name.group(1) if name else "", verts, tris))
    return out


def volume(verts, tris):
    total = 0.0
    for a, b, c in tris:
        p, q, r = verts[a], verts[b], verts[c]
        total += (p[0] * (q[1] * r[2] - q[2] * r[1])
                  - p[1] * (q[0] * r[2] - q[2] * r[0])
                  + p[2] * (q[0] * r[1] - q[1] * r[0])) / 6.0
    return abs(total)


def write(path, objects):
    """One mesh object and one build item per (name, vertices, triangles)."""
    out = ['<?xml version="1.0" encoding="UTF-8"?>\n'
           '<model unit="millimeter" xml:lang="en-US" '
           'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n <resources>\n']
    for k, (name, verts, tris) in enumerate(objects, start=1):
        out.append('  <object id="%d" name="%s" type="model">\n   <mesh>\n    <vertices>\n' % (k, name))
        out.extend('     <vertex x="%r" y="%r" z="%r"/>\n' % (float(x), float(y), float(z))
                   for x, y, z in verts)
        out.append("    </vertices>\n    <triangles>\n")
        out.extend('     <triangle v1="%d" v2="%d" v3="%d"/>\n' % t for t in tris)
        out.append("    </triangles>\n   </mesh>\n  </object>\n")
    out.append(" </resources>\n <build>\n")
    out.extend('  <item objectid="%d"/>\n' % k for k in range(1, len(objects) + 1))
    out.append(" </build>\n</model>\n")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", TYPES)
        z.writestr("_rels/.rels", RELS)
        z.writestr(MODEL, "".join(out))


def _join(objects):
    verts, tris = [], []
    for _name, v, t in objects:
        base = len(verts)
        verts.extend(v)
        tris.extend((a + base, b + base, c + base) for a, b, c in t)
    return verts, tris


def regroup(src, dst, name):
    """Join the sail_ bodies of `src` into <name>_clear and the band_ bodies
    into <name>_black, and write those two parts to `dst`. Returns
    {part name: volume}."""
    objects = read_objects(src)
    stray = [n for n, _v, _t in objects if not n.startswith(("sail_", "band_"))]
    if stray:
        raise ValueError("neither a band nor the sail: %s" % ", ".join(stray))
    clear = [o for o in objects if o[0].startswith("sail_")]
    black = [o for o in objects if o[0].startswith("band_")]
    if not black:
        raise ValueError("no band in %s" % src)
    if not clear:
        raise ValueError("no sail in %s" % src)
    parts = [("%s_clear" % name,) + _join(clear), ("%s_black" % name,) + _join(black)]
    write(dst, parts)
    return dict((n, volume(v, t)) for n, v, t in parts)


if __name__ == "__main__":
    for part, vol in regroup(sys.argv[1], sys.argv[2], sys.argv[3]).items():
        print("%s: %.1f mm3" % (part, vol))
