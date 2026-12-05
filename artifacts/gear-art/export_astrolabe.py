"""Build the design page for the chosen layout, Astrolabe (revision 4).

    python artifacts/gear-art/export_astrolabe.py <out.html>

Runs gen_astrolabe's checks, then writes the page from
astrolabe_template.html and gear-layouts.json beside it (the gear
outlines, which the page fetches). Exits non-zero if any check fails.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import export_alts  # noqa: E402
import gen_astrolabe as A  # noqa: E402
import gen_layout as G  # noqa: E402

DATA_FILE = export_alts.DATA_FILE


def pts(points):
    return " ".join("%.1f,%.1f" % (x, -y) for x, y in points)


def tag(n, x, y, r=6.5, cls="bk-num"):
    return ('<g class="%s" transform="translate(%.2f %.2f)"><circle r="%s"/>'
            '<text y="%s">%s</text></g>' % (cls, x, -y, r, r * 0.06, n))


def back_svg(d, s):
    """Rear housing to scale, seen from the front through the plate (the
    same way round as the dial)."""
    ax, ay = s["motor"]["a"]
    bx, by = s["motor"]["b"]
    y0 = A.BAY[1]

    def motor(x, y, deg):
        return ('<g transform="translate(%.1f %.1f) rotate(%.1f)">'
                '<rect class="bk-motor" x="-6" y="-5" width="12" height="10"'
                ' rx="1"/><circle class="bk-shaft" r="1.6"/></g>'
                % (x, -y, -deg))

    out = ['<svg class="back" viewBox="-134 -134 268 276" role="img" '
           'aria-label="Rear housing layout, to scale: a round stand-off '
           'behind the centre with the wall keyhole, motor A just below '
           'left of centre, motor B at the bottom, and a control bay across '
           'the lower part with a knob and a switch each side of motor B. '
           'Two candidate USB-C positions are marked: 7a under the bay, with '
           'its cable dropping straight down, and 7b on the right-hand wall, '
           'with its cable coming out from behind the rim at the lower right '
           'and hanging beside the piece.">',
           '<circle class="bk-plate" r="%.1f"/>' % G.PLATE_R,
           '<circle class="bk-hint" r="%.1f"/>' % d.g["b_ring"]["r_out"],
           '<polygon class="bk-house" points="%s"/>'
           % pts(s["housing"].exterior.coords),
           motor(ax, ay, 0), motor(bx, by, s["pod_deg"]),
           '<circle class="bk-key" cx="0" cy="-24" r="4.5"/>',
           '<rect class="bk-key" x="-2.3" y="-33" width="4.6" height="9"/>']
    for x, y in s["screws"]:
        out.append('<circle class="bk-pil" cx="%.1f" cy="%.1f" r="%.1f"/>'
                   % (x, -y, A.PILLAR_R))
    # parts hang from the bay's underside, so they show below its edge
    drop = {"knob": (8.0, 12.0, 0.0), "dir": (2.0, 9.0, 0.0),
            "usb": (5.0, 3.0, 11.0)}
    for nm, (x, _z, _hx, _hz, _up) in A.CONTROLS.items():
        hw, length, off = drop[nm.split("_")[0]]
        out.append('<rect class="bk-ctl" x="%.1f" y="%.1f" width="%.1f" '
                   'height="%.1f" rx="1"/>'
                   % (x - hw, -y0 + off, 2 * hw, length))
    c = A.CONTROLS
    # the two candidate USB-C positions, each with its plug and cable
    ux, x1 = c["usb_c"][0], A.BAY[2]
    uy = A.USB_SIDE[0]
    out += [
        '<path class="bk-cable" d="M%.1f %.1f V140"/>' % (ux, -y0 + 14),
        '<rect class="bk-ctl" x="%.1f" y="%.1f" width="%.1f" height="7" '
        'rx="1"/>' % (x1, -uy - 3.5, A.USB_PLUG_LEN),
        '<path class="bk-cable" d="M%.1f %.1f q8 0 8 10 V140"/>'
        % (x1 + A.USB_PLUG_LEN, -uy)]
    out += [tag(1, ax - 17, ay + 12), tag(2, bx, by + 17),
            tag(3, 14, 33), tag(4, 0, -62),
            tag(5, c["knob_a"][0], y0 - 21), tag(5, c["knob_b"][0], y0 - 21),
            tag(6, c["dir_a"][0] - 9, y0 - 6), tag(6, c["dir_b"][0] - 9, y0 - 6),
            tag("7a", ux + 15, y0 - 15),
            tag("7b", x1 + 13, uy + 12),
            tag(8, s["can_screws"][0][0] + 11, s["can_screws"][0][1] + 4),
            '</svg>']
    return "".join(out)


def bay_svg(s):
    """The bay's underside, looking up: across the piece by depth."""
    x0, _y0, x1, _y1 = A.BAY
    bx = s["motor"]["b"][0]
    label = {"knob_a": "speed A", "dir_a": "dir A", "usb_c": "USB-C",
             "knob_b": "speed B", "dir_b": "dir B"}
    out = ['<svg class="bay" viewBox="%.0f -9 %.0f 58" role="img" '
           'aria-label="Underside of the control bay, to scale. From left '
           'to right: speed knob B, direction switch B, motor B in the '
           'middle, then direction switch A with the USB-C socket behind '
           'it, and speed knob A.">' % (x0 - 4, x1 - x0 + 8),
           '<rect class="bk-house" x="%.1f" y="0" width="%.1f" height="%.1f"/>'
           % (x0, x1 - x0, A.HOUSING_DEPTH),
           '<rect class="bay-pod" x="%.1f" y="0" width="%.1f" height="%.1f"/>'
           % (bx - A.POD_R, 2 * A.POD_R, A.HOUSING_DEPTH),
           '<text class="bay-txt" x="%.1f" y="21">motor B</text>' % bx,
           '<text class="bay-edge" x="%.1f" y="-3">plate side</text>' % x0,
           '<text class="bay-edge" x="%.1f" y="47">wall side</text>' % x0]
    for nm, (x, z, hx, hz, _up) in A.CONTROLS.items():
        out.append('<rect class="bay-part" x="%.1f" y="%.1f" width="%.1f" '
                   'height="%.1f" rx="1"/>' % (x - hx, z - hz, 2 * hx, 2 * hz))
        out.append('<text class="bay-txt" x="%.1f" y="%.1f">%s</text>'
                   % (x, z + 1.6, label[nm]))
    out.append('</svg>')
    return "".join(out)


def section_svg(d):
    """Radial cross-section through one guide block, to scale. Radius runs
    left to right, height up from the back of the plate. The two places
    the ring touches are drawn in the highlight colour."""
    ring = d.g["b_ring"]
    root, tip, r_out = ring["spec_int"]["root"], ring["spec_int"]["tip"], \
        ring["r_out"]
    z1, zp, x0, ch = A.Z_L1, A.Z_P1, 104.0, A.RAIL_CHAMFER
    r0, r1 = A.RING_RAIL
    block_in = r_out + A.PAD_GAP + A.RIB_PROUD
    out = ['<svg class="section" viewBox="%.0f -16 24 17.5" role="img" '
           'aria-label="Cross-section at a guide block: the ring rests on '
           'the thin crest of a ridge on the plate, and its edge faces a '
           'narrow rib on the block at the rim. A keeper screwed to the '
           'block overlaps the ring from above.">' % x0]

    def rect(cls, ra, rb, za, zb):
        out.append('<rect class="%s" x="%.2f" y="%.2f" width="%.2f" '
                   'height="%.2f"/>' % (cls, ra, -zb, rb - ra, zb - za))

    def poly(cls, points):
        out.append('<polygon class="%s" points="%s"/>' % (
            cls, " ".join("%.2f,%.2f" % (r, -z) for r, z in points)))

    rect("sec-plate", x0, G.PLATE_R, 0, A.PLATE_T)
    rect("sec-plate", G.RIM_IN_R, G.PLATE_R, A.PLATE_T, 16.0)
    poly("sec-touch", [(r0, A.PLATE_T), (r1, A.PLATE_T), (r1, z1 - ch),
                       (r1 - ch, z1), (r0 + ch, z1), (r0, z1 - ch)])
    rect("sec-plate", block_in, G.RIM_IN_R, A.PLATE_T, zp)
    rect("sec-touch", r_out + A.PAD_GAP, block_in, A.PLATE_T, zp)
    rect("sec-teeth", tip, root, z1, z1 + A.GEAR_T)
    c = 0.5
    poly("sec-ring", [(root, z1), (r_out - c, z1), (r_out, z1 + c),
                      (r_out, z1 + A.GEAR_T - c), (r_out - c, z1 + A.GEAR_T),
                      (root, z1 + A.GEAR_T)])
    rect("sec-keep", A.KEEPER_IN_R, G.RIM_IN_R - 0.4, zp, zp + A.CAP_T)
    rect("sec-screw", A.PAD_SCREW_R - 1.5, A.PAD_SCREW_R + 1.5,
         zp + A.CAP_T - 8.0, zp + A.CAP_T)
    rect("sec-screw", A.PAD_SCREW_R - 2.85, A.PAD_SCREW_R + 2.85,
         zp + A.CAP_T, zp + A.CAP_T + A.HEAD_H)
    out.append('</svg>')
    return "".join(out)


def touch_svg(d, s, zoom):
    """The plate seen from the front with the ring lifted off: what the
    ring touches. zoom=False draws the whole plate, zoom=True one guide
    block (the one at the top), both to scale."""
    ring = d.g["b_ring"]
    r_out, tip = ring["r_out"], ring["spec_int"]["tip"]
    r0, r1 = A.RING_RAIL
    mid, ch = (r0 + r1) / 2.0, A.RAIL_CHAMFER
    if zoom:
        box = "-13 -127 26 23"
        label = ("Close-up of the guide block at the top of the plate, from "
                 "the front, with the ring lifted off: the ridge the ring "
                 "rests on, and the narrow rib its edge runs against.")
    else:
        box = "-134 -134 268 268"
        label = ("The plate from the front with the ring lifted off: one "
                 "ridge runs the full circle under where the ring sits, and "
                 "there are six guide blocks round the rim.")
    k = 1.0 if zoom else 3.0          # thin features drawn bolder when small
    out = ['<svg class="%s" viewBox="%s" role="img" aria-label="%s">'
           % ("touch zoom" if zoom else "touch", box, label),
           '<circle class="bk-rim" r="%.1f"/>' % G.PLATE_R,
           '<circle class="bk-plate" r="%.1f"/>' % G.RIM_IN_R,
           '<circle class="tc-base" r="%.2f" stroke-width="%.2f"/>'
           % (mid, r1 - r0),
           '<circle class="tc-touch" r="%.2f" stroke-width="%.2f"/>'
           % (mid, (r1 - r0 - 2 * ch) * k),
           '<circle class="bk-hint" r="%.1f"/>' % r_out,
           '<circle class="bk-hint" r="%.1f"/>' % tip]
    for pad, rib in zip(s["pads"], s["ribs"]):
        out.append('<polygon class="tc-block" points="%s"/>'
                   % pts(list(pad.exterior.coords)[:-1]))
        if zoom:
            out.append('<polygon class="tc-rib" points="%s"/>'
                       % pts(list(rib.exterior.coords)[:-1]))
    if zoom:
        x, y = s["pad_screws"][1]
        out.append('<circle class="bk-key" cx="%.2f" cy="%.2f" r="%.2f"/>'
                   % (x, -y, G.PILOT_R))
    else:
        for x, y in s["pad_screws"]:
            out.append('<circle class="tc-rib" cx="%.2f" cy="%.2f" r="3.2"/>'
                       % (x * 0.975, -y * 0.975))
    out.append('</svg>')
    return "".join(out)


def main(out_path):
    d, s, ok = A.build()
    if not ok:
        raise SystemExit("Astrolabe failed its checks; page not built")
    lay = export_alts.alternative(d)
    lay["caps"] = [[list(c) for c in spots] for spots in s["caps"]]
    halo = [x for x in lay["gears"] if x["id"] == "b_halo"][0]
    halo["variants"] = {k: export_alts.E.rings(d.poly(A.halo_variant(d, k)))
                        for k in A.HALO_OPTIONS}
    root = d.g["b_halo"]["spec"]["root"]
    span = {k: 2 * 3.141592653589793 * (root - o["rim"]) / o["spokes"]
            - o["spoke_w"] for k, o in A.HALO_OPTIONS.items()}
    lay["screws"] = [list(c) for c in s["bar_screws"] + s["pad_screws"]]
    blob = json.dumps(dict(plateR=G.PLATE_R, rimR=G.RIM_IN_R, capR=G.CAP_R,
                           designs=[lay]), separators=(",", ":"))
    page = (HERE / "astrolabe_template.html").read_text(encoding="utf-8")
    fills = {
        "@@BACK_SVG@@": back_svg(d, s), "@@BAY_SVG@@": bay_svg(s),
        "@@SECTION_SVG@@": section_svg(d),
        "@@TOUCH_SVG@@": touch_svg(d, s, False),
        "@@TOUCH_ZOOM_SVG@@": touch_svg(d, s, True),
        "@@CREST@@": "%.1f" % (A.RING_RAIL[1] - A.RING_RAIL[0]
                               - 2 * A.RAIL_CHAMFER),
        "@@N_PARTS@@": str(sum(s["parts"].values())),
        "@@N_SCREWS@@": str(s["n_screws"]),
        "@@N_CAPS@@": str(s["parts"]["caps"]),
        "@@N_HOUSING_SCREWS@@": str(len(s["screws"])),
        "@@DEPTH@@": "%.0f" % s["depth"],
        "@@HALO4_BAND@@": "%.1f" % A.HALO_OPTIONS["four"]["rim"],
        "@@HALO6_BAND@@": "%.1f" % A.HALO_OPTIONS["six"]["rim"],
        "@@HALO4_SPAN@@": "%.0f" % span["four"],
        "@@HALO6_SPAN@@": "%.0f" % span["six"],
    }
    for mark, text in fills.items():
        if mark not in page:
            raise SystemExit("astrolabe_template.html lacks %s" % mark)
        page = page.replace(mark, text)
    if "@@" in page or DATA_FILE not in page:
        raise SystemExit("astrolabe_template.html has a stray marker or "
                         "does not fetch %s" % DATA_FILE)
    out = Path(out_path)
    out.write_text(page, encoding="utf-8", newline="\n")
    (out.parent / DATA_FILE).write_text(blob, encoding="utf-8", newline="\n")
    print("wrote %s (%d bytes) and %s (%d bytes)"
          % (out, len(page), DATA_FILE, len(blob)))
    print("  parts %s, screws %d" % (s["parts"], s["n_screws"]))
    for r in lay["rows"]:
        print("  %-28s %s %-6s %-12s %5.1f rpm at 25"
              % (r["label"], r["train"], r["layer"], r["teeth"],
                 r["speed"] * 25))


if __name__ == "__main__":
    main(sys.argv[1])
