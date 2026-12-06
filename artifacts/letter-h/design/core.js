/* Letter H design core: silhouette, text layout and the spec that the Fusion
 * generator consumes. Runs unchanged in the design page and under node
 * (tools/default_spec.js), so the page preview and the generated script are
 * laid out by the same code. Units: mm. Face-local axes: u right, v up, as
 * the viewer sees that face. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.HCore = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var G = null;                       // glyph table, set by init()
  var FIXED = { letter_h: 100, corner_r: 2, edge_ch: 1, inlay_d: 0.6, deboss_d: 0.6 };
  var NOZZLE = 0.4;

  var PALETTES = {
    darcula: { name: 'Darcula', note: 'IntelliJ and Rider classic dark',
      body: '#2b2b2b', slots: ['#a9b7c6', '#cc7832', '#6a8759'] },
    darkplus: { name: 'Dark+', note: 'VS Code and Visual Studio dark',
      body: '#1e1e1e', slots: ['#d4d4d4', '#569cd6', '#ce9178'] },
    terminal: { name: 'Terminal', note: 'black, white and one warm accent',
      body: '#18181a', slots: ['#ececec', '#d97757', '#8d8d94'] },
    paper: { name: 'Light', note: 'IntelliJ Light',
      body: '#f3f1ea', slots: ['#1f2328', '#0033b3', '#067d17'] }
  };

  var PRESETS = {
    decrement: {
      label: 'Decrement', shape: 'slab', palette: 'darcula', accents: 3,
      front: { finish: 'inlay', bar: 'grade--;', top: "char grade = 'I';", bottom: '' },
      back: { bar: '', top: 'promote: I -> H', bottom: 'Co-Authored-By: Claude' }
    },
    statement: {
      label: 'Statement', shape: 'slab', palette: 'darkplus', accents: 2,
      front: { finish: 'inlay', bar: 'grade--;', top: '', bottom: '' },
      back: { bar: '', top: 'promote: I -> H', bottom: 'Co-Authored-By: Claude' }
    },
    terminal: {
      label: 'Slash command', shape: 'slab', palette: 'terminal', accents: 2,
      front: { finish: 'inlay', bar: '', top: '> /promote', bottom: '' },
      back: { bar: '', top: "You're absolutely right!", bottom: '' }
    },
    braces: {
      label: 'Braces', shape: 'braces', palette: 'darcula', accents: 1,
      front: { finish: 'deboss', bar: '', top: '', bottom: '' },
      back: { bar: '', top: '', bottom: '' }
    }
  };

  function defaultState(presetId) {
    var id = PRESETS[presetId] ? presetId : 'decrement';
    var p = PRESETS[id];
    var pal = PALETTES[p.palette];
    return {
      preset: id, shape: p.shape,
      letter_w: p.shape === 'braces' ? 78 : 76, stroke: p.shape === 'braces' ? 11 : 16,
      depth: 30,
      front: { finish: p.front.finish, bar: p.front.bar, top: p.front.top, bottom: p.front.bottom },
      back: { bar: p.back.bar, top: p.back.top, bottom: p.back.bottom },
      palette: p.palette, accents: p.accents,
      colours: { body: p.shape === 'braces' ? '#cc7832' : pal.body, slots: pal.slots.slice() }
    };
  }

  // ---- silhouette -------------------------------------------------------

  function seg(a, b, c, sweep) {      // line when c is undefined
    return c ? { a: a, b: b, c: c, sweep: sweep } : { a: a, b: b };
  }
  function mirror(s, sx, sy) {        // mirror then reverse: keeps the outline's sense
    function m(p) { return [p[0] * sx, p[1] * sy]; }
    return s.c ? { a: m(s.b), b: m(s.a), c: m(s.c), sweep: s.sweep } : { a: m(s.b), b: m(s.a) };
  }

  function slabDims(st) {
    return { h: FIXED.letter_h / 2, a: st.letter_w / 2, b: st.letter_w / 2 - st.stroke,
      t: st.stroke / 2, r: FIXED.corner_r };
  }

  function slabSegs(st) {
    var d = slabDims(st), r = d.r;
    var v = [[-d.a, -d.h], [-d.b, -d.h], [-d.b, -d.t], [d.b, -d.t], [d.b, -d.h], [d.a, -d.h],
      [d.a, d.h], [d.b, d.h], [d.b, d.t], [-d.b, d.t], [-d.b, d.h], [-d.a, d.h]];
    var out = [], n = v.length, i, prevEnd = null, first = null;
    for (i = 0; i < n; i++) {
      var p = v[i], q = v[(i + n - 1) % n], w = v[(i + 1) % n];
      var d1 = [Math.sign(p[0] - q[0]), Math.sign(p[1] - q[1])];
      var d2 = [Math.sign(w[0] - p[0]), Math.sign(w[1] - p[1])];
      var turn = d1[0] * d2[1] - d1[1] * d2[0];
      var s0 = [p[0] - r * d1[0], p[1] - r * d1[1]];
      var s1 = [p[0] + r * d2[0], p[1] + r * d2[1]];
      var c = [p[0] - r * d1[0] + r * d2[0], p[1] - r * d1[1] + r * d2[1]];
      if (prevEnd) out.push(seg(prevEnd, s0)); else first = s0;
      out.push(seg(s0, s1, c, turn * Math.PI / 2));
      prevEnd = s1;
    }
    out.push(seg(prevEnd, first));
    return out;
  }

  /* Each leg is a curly brace with its cusp turned inward; a thin bar joins
   * the two cusps. Stroke centreline radii: R1 at the end hooks, R2 at the cusp. */
  function braceDims(st) {
    var s = st.stroke, h = FIXED.letter_h / 2, tip = 4;
    var R1 = s / 2 + 8, R2 = s / 2 + 12, tb = Math.round(s * 0.58 * 2) / 2;
    var xs = -(st.letter_w / 2 - tip - R1);
    return { s: s, h: h, tip: tip, R1: R1, R2: R2, xs: xs, tb: tb };
  }

  function braceSegs(st) {
    var d = braceDims(st), s = d.s, h = d.h, xs = d.xs, R1 = d.R1, R2 = d.R2;
    var hs = s / 2, hb = d.tb / 2, c1 = [xs - R1, h - hs - R1], c2 = [xs + R2, hb + R2 - hs];
    var ro2 = R2 + hs, xn = xs + R2 - Math.sqrt(ro2 * ro2 - c2[1] * c2[1]);
    var q = [
      seg([0, hb], [xs + R2, hb]),
      seg([xs + R2, hb], [xs + hs, c2[1]], c2, -Math.PI / 2),
      seg([xs + hs, c2[1]], [xs + hs, c1[1]]),
      seg([xs + hs, c1[1]], [xs - R1, h], c1, Math.PI / 2),
      seg([xs - R1, h], [xs - R1 - d.tip, h]),
      seg([xs - R1 - d.tip, h], [xs - R1 - d.tip, h - s]),
      seg([xs - R1 - d.tip, h - s], [xs - R1, h - s]),
      seg([xs - R1, h - s], [xs - hs, c1[1]], c1, -Math.PI / 2),
      seg([xs - hs, c1[1]], [xs - hs, c2[1]]),
      seg([xs - hs, c2[1]], [xn, 0], c2, Math.asin(c2[1] / ro2))
    ];
    var left = q.concat(q.slice().reverse().map(function (g) { return mirror(g, 1, -1); }));
    var all = left.concat(left.slice().reverse().map(function (g) { return mirror(g, -1, 1); }));
    // the two bar edges were built in halves: merge the collinear pairs
    var out = [];
    all.forEach(function (g) {
      var p = out[out.length - 1];
      if (p && !p.c && !g.c && Math.abs(p.a[1] - p.b[1]) < 1e-9 && Math.abs(g.a[1] - g.b[1]) < 1e-9 &&
          Math.abs(p.b[1] - g.a[1]) < 1e-9) { out[out.length - 1] = seg(p.a, g.b); } else out.push(g);
    });
    // The outline starts mid-way along the bar's top edge, so its first and
    // last segments are both lines: the generator closes the sketch with one.
    return out;
  }

  function outlineSegs(st) { return st.shape === 'braces' ? braceSegs(st) : slabSegs(st); }

  function segMid(g) {
    var a0 = Math.atan2(g.a[1] - g.c[1], g.a[0] - g.c[0]);
    var r = Math.hypot(g.a[0] - g.c[0], g.a[1] - g.c[1]);
    return [g.c[0] + r * Math.cos(a0 + g.sweep / 2), g.c[1] + r * Math.sin(a0 + g.sweep / 2)];
  }

  function outlinePoly(st, stepDeg) {
    var pts = [];
    outlineSegs(st).forEach(function (g) {
      if (!g.c) { pts.push(g.a); return; }
      var a0 = Math.atan2(g.a[1] - g.c[1], g.a[0] - g.c[0]);
      var r = Math.hypot(g.a[0] - g.c[0], g.a[1] - g.c[1]);
      var n = Math.max(2, Math.ceil(Math.abs(g.sweep) * 180 / Math.PI / (stepDeg || 6)));
      for (var k = 0; k < n; k++) {
        var t = a0 + g.sweep * k / n;
        pts.push([g.c[0] + r * Math.cos(t), g.c[1] + r * Math.sin(t)]);
      }
    });
    return pts;
  }

  function polyArea(p) {
    var s = 0;
    for (var i = 0; i < p.length; i++) {
      var q = p[(i + p.length - 1) % p.length];
      s += q[0] * p[i][1] - p[i][0] * q[1];
    }
    return s / 2;
  }

  // ---- text -------------------------------------------------------------

  var KEYWORDS = ('char int long short byte var val bool boolean double float string String void ' +
    'class record enum interface struct public private protected internal static final sealed ' +
    'readonly const new return if else for while do switch case break using import package ' +
    'namespace this base super null true false extends implements throw try catch finally ' +
    'async await git').split(' ');

  /* Role per character: 0 plain, 1 accent (keywords, operators that change a
   * value, prompt and slash commands), 2 quiet (literals and comments). */
  function roles(text) {
    var out = [], i = 0, n = text.length, k, j;
    function fill(len, role) { for (var z = 0; z < len; z++) out.push(role); }
    while (i < n) {
      var c = text[i], two = text.substr(i, 2);
      if (two === '//' || (c === '#' && (i === 0 || text[i - 1] === ' '))) { fill(n - i, 2); break; }
      if (c === "'" || c === '"') {
        j = text.indexOf(c, i + 1);
        if (j > i && (c === '"' || j - i <= 3)) { fill(j - i + 1, 2); i = j + 1; continue; }
        fill(1, 0); i++; continue;
      }
      if (two === '--' || two === '++' || two === '->' || two === '=>') {
        var word = /^--[A-Za-z]/.test(text.substr(i, 3));
        fill(2, word ? 0 : 1); i += 2; continue;
      }
      if (c === '→' || c === '←' || c === '✓') { fill(1, 1); i++; continue; }
      if ((c === '>' || c === '$') && out.every(function (r, z) { return text[z] === ' '; })) {
        fill(1, 1); i++; continue;
      }
      if (c === '/' && /[A-Za-z]/.test(text[i + 1] || '') && (i === 0 || text[i - 1] === ' ')) {
        k = i + 1; while (k < n && /[A-Za-z0-9_-]/.test(text[k])) k++;
        fill(k - i, 1); i = k; continue;
      }
      if (/[0-9]/.test(c) && !(i > 0 && /[A-Za-z_]/.test(text[i - 1]))) {
        k = i; while (k < n && /[0-9a-fA-FxX._]/.test(text[k])) k++;
        fill(k - i, 2); i = k; continue;
      }
      if (/[A-Za-z_]/.test(c)) {
        k = i; while (k < n && /[A-Za-z0-9_]/.test(text[k])) k++;
        fill(k - i, KEYWORDS.indexOf(text.substring(i, k)) >= 0 ? 1 : 0); i = k; continue;
      }
      fill(1, 0); i++;
    }
    return out;
  }

  function sanitise(text) {
    var out = '';
    for (var i = 0; i < (text || '').length; i++) out += G.glyphs[text[i]] ? text[i] : '?';
    return out.replace(/\s+$/, '');
  }

  function ink(text) {               // ink box of a line set at 1 em, origin at its start
    var x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9, adv = 0;
    for (var i = 0; i < text.length; i++) {
      var g = G.glyphs[text[i]];
      g.polys.forEach(function (pl) {
        pl.p.forEach(function (p) {
          x0 = Math.min(x0, adv + p[0]); x1 = Math.max(x1, adv + p[0]);
          y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]);
        });
      });
      adv += g.adv;
    }
    return { x0: x0, x1: x1, y0: y0, y1: y1, adv: adv, empty: x1 < x0 };
  }

  function regions(st) {
    var m = FIXED.edge_ch + 3;
    if (st.shape === 'braces') return { bar: null, leg: null, legU: 0 };
    return {
      barWide: { len: st.letter_w - 2 * m, thick: st.stroke - 4.4 },
      bar: { len: st.letter_w - 2 * st.stroke - 3, thick: st.stroke - 4.4 },
      leg: { len: FIXED.letter_h - 2 * (m + 1), thick: st.stroke - 5 },
      legU: st.letter_w / 2 - st.stroke / 2
    };
  }

  /* Lay out one face. Every line on a face is set at the same size, like an
   * editor. Leg lines run along the legs so they read upright when the block
   * lies on its side as an I; `top` is the upper serif in that pose. */
  function layoutFace(st, faceName) {
    var face = st[faceName], rg = regions(st), M = G.meta;
    var lines = { bar: sanitise(face.bar), top: sanitise(face.top), bottom: sanitise(face.bottom) };
    if (!rg.leg) { lines.top = ''; lines.bottom = ''; }
    if (!rg.bar) lines.bar = '';
    var legText = !!(lines.top || lines.bottom);
    var barRg = (st.shape === 'braces' || legText) ? rg.bar : rg.barWide;
    var boxes = {}, em = 14, key;
    function fit(text, r) {
      var b = ink(text);
      var tall = Math.max(b.y1, M.asc) - Math.min(b.y0, M.desc);
      return { box: b, em: Math.min(r.thick / tall, r.len / (b.x1 - b.x0)) };
    }
    for (key in lines) {
      if (!lines[key]) continue;
      var f = fit(lines[key], key === 'bar' ? barRg : rg.leg);
      boxes[key] = f.box; em = Math.min(em, f.em);
    }
    var glyphs = [], used = {}, front = faceName === 'front';
    var rot = front ? 90 : -90, dir = front ? 1 : -1;
    var both = !!(lines.top && lines.bottom);
    for (key in lines) {
      var text = lines[key];
      if (!text) continue;
      var b = boxes[key], rl = roles(text), ox, oy, r;
      var cy = (b.y0 + b.y1) / 2 * em, cx = (b.x0 + b.x1) / 2 * em;
      if (key === 'bar') {
        r = 0; ox = -cx; oy = -cy;
      } else {
        // text x runs along dir * v; text y (glyph up) points to -dir * u
        r = rot;
        var legCentreU = (key === 'top' ? -1 : 1) * dir * rg.legU;
        var start = both ? -rg.leg.len / 2 - b.x0 * em : -cx;
        ox = legCentreU + dir * cy;
        oy = dir * start;
      }
      var adv = 0;
      for (var i = 0; i < text.length; i++) {
        var ch = text[i], g = G.glyphs[ch];
        if (g.polys.length) {
          var slot = Math.min(rl[i], st.accents - 1);
          if (!front || face.finish !== 'inlay') slot = 0;
          used[slot] = true;
          var gx = adv * em, x, y;
          if (r === 0) { x = ox + gx; y = oy; }
          else { x = ox; y = oy + dir * gx; }
          glyphs.push({ f: faceName, c: ch, s: slot, x: round(x), y: round(y), r: r, em: round(em) });
        }
        adv += g.adv;
      }
    }
    return { glyphs: glyphs, em: glyphs.length ? em : 0, lines: lines, slots: Object.keys(used).length,
      barWide: !legText && st.shape !== 'braces' };
  }

  function round(v) { return Math.round(v * 1000) / 1000; }

  /* Glyph polygons in model coordinates (x right, y up, seen from the front).
   * Returns [{d: depth, p: [[x, y], ...]}]. */
  function glyphPolys(gl) {
    var g = G.glyphs[gl.c], a = gl.r * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
    var flip = gl.f === 'back' ? -1 : 1;
    return g.polys.map(function (pl) {
      return { d: pl.d, p: pl.p.map(function (p) {
        var u = gl.x + (p[0] * ca - p[1] * sa) * gl.em;
        var v = gl.y + (p[0] * sa + p[1] * ca) * gl.em;
        return [flip * u, v];
      }) };
    });
  }

  // ---- numbers the page reports ----------------------------------------

  function metrics(st, lay) {
    var M = G.meta, c = FIXED.edge_ch, h = FIXED.letter_h / 2, w = st.letter_w / 2;
    var area = Math.abs(polyArea(outlinePoly(st, 3)));
    var deg = function (base, cg) { return Math.atan2(base, cg) * 180 / Math.PI; };
    var halfD = st.depth / 2 - c;
    var sideH = st.shape === 'braces' ? w : w - FIXED.corner_r;
    var sideI = st.shape === 'braces' ? h : h - FIXED.corner_r;
    var out = {
      volume_cm3: area * st.depth / 1000,
      tip: { h_fb: deg(halfD, h), h_side: deg(sideH, h), i_fb: deg(halfD, w), i_side: deg(sideI, w) },
      faces: {}
    };
    out.mass_g = [out.volume_cm3 * 1.24 * 0.35, out.volume_cm3 * 1.24 * 0.45];
    ['front', 'back'].forEach(function (f) {
      var em = lay[f].em;
      out.faces[f] = em ? { em: em, cap: em * M.cap, stroke: em * M.thin,
        ok: em * M.thin >= 2 * NOZZLE, readable: em * M.thin >= 1.5 * NOZZLE } : null;
    });
    var filaments = 1;
    if (st.front.finish === 'inlay' && lay.front.glyphs.length) filaments += lay.front.slots;
    out.filaments = filaments;
    return out;
  }

  function layout(st) { return { front: layoutFace(st, 'front'), back: layoutFace(st, 'back') }; }

  function buildSpec(st) {
    var lay = layout(st), m = metrics(st, lay), slab = st.shape !== 'braces';
    var segs = outlineSegs(st);
    return {
      v: 1, preset: st.preset, shape: st.shape,
      params: { letter_h: FIXED.letter_h, letter_w: st.letter_w, leg_w: st.stroke,
        bar_t: slab ? st.stroke : braceDims(st).tb,
        depth: st.depth, corner_r: slab ? FIXED.corner_r : 0, edge_ch: FIXED.edge_ch,
        inlay_d: FIXED.inlay_d, deboss_d: FIXED.deboss_d },
      outline: { start: segs[0].a.map(round), segs: segs.map(function (g) {
        return g.c ? ['A'].concat(segMid(g).map(round), g.b.map(round)) : ['L'].concat(g.b.map(round));
      }) },
      front: { finish: st.front.finish, bar: lay.front.lines.bar, top: lay.front.lines.top,
        bottom: lay.front.lines.bottom },
      back: { finish: 'deboss', bar: lay.back.lines.bar, top: lay.back.lines.top,
        bottom: lay.back.lines.bottom },
      colours: { body: st.colours.body, slots: st.colours.slots.slice(0, st.accents) },
      glyphs: lay.front.glyphs.concat(lay.back.glyphs).map(function (g) {
        return [g.f === 'front' ? 0 : 1, g.c, g.s, g.x, g.y, g.r, g.em];
      }),
      report: { volume_cm3: round(m.volume_cm3), tip_h_front_back_deg: round(m.tip.h_fb),
        filaments: m.filaments }
    };
  }

  return {
    init: function (glyphData) { G = glyphData; },
    FIXED: FIXED, PALETTES: PALETTES, PRESETS: PRESETS, NOZZLE: NOZZLE,
    defaultState: defaultState, outlineSegs: outlineSegs, outlinePoly: outlinePoly,
    layout: layout, glyphPolys: glyphPolys, metrics: metrics, buildSpec: buildSpec,
    roles: roles, sanitise: sanitise, polyArea: polyArea
  };
});
