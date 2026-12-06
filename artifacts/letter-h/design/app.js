/* Grade H letter: the design page. core.js owns the geometry and layout;
 * this file is controls, the 3D preview, and the hand-off. */
(function () {
  'use strict';

  var H = window.HCore;
  H.init(window.H_GLYPHS);

  var $ = function (id) { return document.getElementById(id); };
  var LS_KEY = 'grade-h-letter-v1';
  var DOC_PATH = 'handoff/current';
  var reduceMotion = !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches);

  var NOTES = {
    decrement: {
      tag: 'Recommended',
      blurb: 'One line of code per pose',
      why: 'Two lines of code, one for each pose. On its side it reads <code>char grade = \'I\';</code>. ' +
        'Stand it up and the crossbar reads <code>grade--;</code>, which is what turns an I into an H. ' +
        'Both lines compile in Java and in C#.',
      watch: 'Four filaments, and the crossbar line is the smallest lettering of any direction here. ' +
        'The back engraves <code>Co-Authored-By: Claude</code>, the trailer Claude Code adds to a commit. ' +
        'Someone who sees it daily will laugh; it can also read as crediting the tool for her promotion. ' +
        'Change it under Words if in doubt.'
    },
    statement: {
      blurb: 'Just the operator, large',
      why: 'Only <code>grade--;</code>, as large as the crossbar allows, with the operator in the accent colour. ' +
        'The front stays quiet and the line reads from across a room.',
      watch: 'Nothing on the front explains itself when it lies as an I. The back carries the rest.'
    },
    terminal: {
      blurb: 'A Claude Code prompt',
      why: '<code>&gt; /promote</code> runs along one leg, so it reads level when the letter lies as an I: ' +
        'the command first, then the result when you stand it up. The back holds the reply every Claude Code user knows.',
      watch: 'Lands only with someone who lives in Claude Code, and the line runs sideways when it stands as an H.'
    },
    braces: {
      blurb: 'Two curly braces, no words',
      why: 'No words. Each leg is a curly brace with its point turned inward, the character Java and C# are both built from. ' +
        'One filament, and the outline does the work.',
      watch: 'The weakest I of the four: on its side it is two braces, not a letter. The legs are too curved to carry lettering.'
    }
  };

  // ---- state ------------------------------------------------------------

  function hex(v, fallback) { return /^#[0-9a-fA-F]{6}$/.test(v || '') ? v.toLowerCase() : fallback; }
  function str(v, max) { return typeof v === 'string' ? v.slice(0, max) : ''; }
  function num(v, lo, hi, fallback) { v = Number(v); return isFinite(v) ? Math.min(hi, Math.max(lo, v)) : fallback; }

  function limits(shape) {
    return shape === 'braces' ? { w: [72, 84], s: [10, 13] } : { w: [68, 84], s: [14, 18] };
  }

  /* Anything read back from storage is rebuilt field by field, never trusted. */
  function clean(raw) {
    if (!raw || typeof raw !== 'object') return null;
    var base = H.defaultState(H.PRESETS[raw.preset] ? raw.preset : 'decrement');
    var shape = raw.shape === 'braces' ? 'braces' : 'slab', lim = limits(shape);
    var f = raw.front || {}, b = raw.back || {}, c = raw.colours || {}, slots = Array.isArray(c.slots) ? c.slots : [];
    return {
      preset: base.preset, shape: shape,
      letter_w: num(raw.letter_w, lim.w[0], lim.w[1], shape === base.shape ? base.letter_w : lim.w[0]),
      stroke: num(raw.stroke, lim.s[0], lim.s[1], shape === base.shape ? base.stroke : lim.s[0]),
      depth: num(raw.depth, 26, 40, 30),
      front: { finish: f.finish === 'deboss' ? 'deboss' : 'inlay', bar: str(f.bar, 24), top: str(f.top, 30), bottom: str(f.bottom, 30) },
      back: { bar: str(b.bar, 24), top: str(b.top, 30), bottom: str(b.bottom, 30) },
      palette: H.PALETTES[raw.palette] ? raw.palette : 'custom',
      accents: num(raw.accents, 1, 3, base.accents) | 0,
      colours: { body: hex(c.body, base.colours.body), slots: [0, 1, 2].map(function (i) { return hex(slots[i], base.colours.slots[i]); }) }
    };
  }

  function restoreLocal() {
    try { return clean(JSON.parse(localStorage.getItem(LS_KEY))); } catch (e) { return null; }
  }
  function persistLocal() {
    try { localStorage.setItem(LS_KEY, JSON.stringify(state)); } catch (e) { /* storage is a convenience */ }
  }

  var hadLocal = restoreLocal();
  var state = hadLocal || H.defaultState('decrement');
  var touched = false;
  var derived = null;

  // ---- colour helpers ----------------------------------------------------

  function rgb(h) { return [parseInt(h.substr(1, 2), 16), parseInt(h.substr(3, 2), 16), parseInt(h.substr(5, 2), 16)]; }
  function toHex(c) {
    return '#' + c.map(function (v) { return ('0' + Math.round(Math.min(255, Math.max(0, v))).toString(16)).slice(-2); }).join('');
  }
  /* Engraving has no colour of its own: show it as the body in shadow, or
   * catching light when the body is already near black. */
  function engraved(body) {
    var c = rgb(body), lum = (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255;
    return toHex(lum < 0.28 ? c.map(function (v) { return v + (255 - v) * 0.2; }) : c.map(function (v) { return v * 0.62; }));
  }
  function glyphColour(st, g) {
    return g.f === 'front' && st.front.finish === 'inlay' ? st.colours.slots[g.s] : engraved(st.colours.body);
  }

  // ---- flat drawings (preset thumbnails, and the fallback preview) ------

  function fx(v) { return (Math.round(v * 100) / 100).toString(); }
  function pathOf(poly, flip) {
    return 'M' + poly.map(function (p) { return fx(flip * p[0]) + ',' + fx(-p[1]); }).join('L') + 'Z';
  }
  function faceSvg(st, face, label) {
    var lay = H.layout(st)[face], flip = face === 'back' ? -1 : 1, byFill = {};
    lay.glyphs.forEach(function (g) {
      var fill = glyphColour(st, g);
      H.glyphPolys(g).forEach(function (pl) { byFill[fill] = (byFill[fill] || '') + pathOf(pl.p, flip); });
    });
    var out = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-46 -53 92 106" role="img" aria-label="' + label + '">' +
      '<path d="' + pathOf(H.outlinePoly(st, 6), flip) + '" fill="' + st.colours.body + '"/>';
    Object.keys(byFill).forEach(function (fill) { out += '<path fill-rule="evenodd" d="' + byFill[fill] + '" fill="' + fill + '"/>'; });
    return out + '</svg>';
  }

  // ---- controls ----------------------------------------------------------

  var presetsEl = $('presets'), palettesEl = $('palettes');
  var textIds = { 'f-bar': ['front', 'bar'], 'f-top': ['front', 'top'], 'f-bottom': ['front', 'bottom'],
    'b-bar': ['back', 'bar'], 'b-top': ['back', 'top'], 'b-bottom': ['back', 'bottom'] };

  Object.keys(H.PRESETS).forEach(function (id) {
    var b = document.createElement('button');
    b.type = 'button'; b.className = 'preset'; b.setAttribute('role', 'radio'); b.dataset.id = id;
    b.innerHTML = faceSvg(H.defaultState(id), 'front', H.PRESETS[id].label + ', front face') +
      (NOTES[id].tag ? '<span class="tag">' + NOTES[id].tag + '</span>' : '') +
      '<b>' + H.PRESETS[id].label + '</b><small>' + NOTES[id].blurb + '</small>';
    b.addEventListener('click', function () { state = H.defaultState(id); touched = true; syncControls(); refresh(); });
    presetsEl.appendChild(b);
  });

  Object.keys(H.PALETTES).forEach(function (id) {
    var p = H.PALETTES[id], b = document.createElement('button');
    b.type = 'button'; b.className = 'palette'; b.dataset.id = id; b.title = p.note;
    b.innerHTML = '<span class="dots">' + [p.body].concat(p.slots).map(function (c) {
      return '<i style="background:' + c + '"></i>';
    }).join('') + '</span>' + p.name;
    b.addEventListener('click', function () {
      state.palette = id; state.colours = { body: p.body, slots: p.slots.slice() };
      touched = true; syncControls(); refresh();
    });
    palettesEl.appendChild(b);
  });

  Object.keys(textIds).forEach(function (id) {
    $(id).addEventListener('input', function () {
      state[textIds[id][0]][textIds[id][1]] = this.value; touched = true; refresh();
    });
  });
  ['finish-inlay', 'finish-deboss'].forEach(function (id) {
    $(id).addEventListener('change', function () {
      if (this.checked) { state.front.finish = this.value; touched = true; syncControls(); refresh(); }
    });
  });
  Array.prototype.forEach.call($('accents').children, function (b) {
    b.addEventListener('click', function () { state.accents = Number(b.dataset.n); touched = true; syncControls(); refresh(); });
  });
  [['c-body', -1], ['c-0', 0], ['c-1', 1], ['c-2', 2]].forEach(function (pair) {
    $(pair[0]).addEventListener('input', function () {
      if (pair[1] < 0) state.colours.body = this.value; else state.colours.slots[pair[1]] = this.value;
      state.palette = 'custom'; touched = true; syncControls(); refresh();
    });
  });
  [['s-width', 'letter_w'], ['s-stroke', 'stroke'], ['s-depth', 'depth']].forEach(function (pair) {
    $(pair[0]).addEventListener('input', function () { state[pair[1]] = Number(this.value); touched = true; refresh(); });
  });
  $('panel').addEventListener('submit', function (e) { e.preventDefault(); });

  function syncControls() {
    var braces = state.shape === 'braces', inlay = state.front.finish === 'inlay' && !braces, lim = limits(state.shape);
    Array.prototype.forEach.call(presetsEl.children, function (b) {
      b.setAttribute('aria-checked', b.dataset.id === state.preset ? 'true' : 'false');
    });
    $('why').innerHTML = '<p>' + NOTES[state.preset].why + '</p><p class="watch"><b>Watch out.</b> ' + NOTES[state.preset].watch + '</p>';
    Object.keys(textIds).forEach(function (id) {
      var el = $(id), v = state[textIds[id][0]][textIds[id][1]];
      if (el.value !== v) el.value = v;
      el.disabled = braces;
    });
    $('words-note').textContent = braces ?
      'The brace legs leave no flat run for lettering, so this direction is shape only.' :
      'Set in JetBrains Mono ExtraBold. Leg lines run along the legs, so they read level when the letter lies on its side as an I.';
    $('finish-inlay').checked = state.front.finish === 'inlay';
    $('finish-deboss').checked = state.front.finish === 'deboss';
    $('finish-inlay').disabled = $('finish-deboss').disabled = braces;
    Array.prototype.forEach.call(palettesEl.children, function (b) {
      b.setAttribute('aria-pressed', b.dataset.id === state.palette ? 'true' : 'false');
    });
    Array.prototype.forEach.call($('accents').children, function (b) {
      b.setAttribute('aria-checked', Number(b.dataset.n) === state.accents ? 'true' : 'false');
      b.disabled = !inlay;
    });
    $('c-body').value = state.colours.body;
    [0, 1, 2].forEach(function (i) {
      var el = $('c-' + i), off = !inlay || i >= state.accents;
      el.value = state.colours.slots[i]; el.disabled = off;
      el.parentNode.classList.toggle('is-off', off);
    });
    var w = $('s-width'), s = $('s-stroke');
    w.min = lim.w[0]; w.max = lim.w[1]; w.value = state.letter_w;
    s.min = lim.s[0]; s.max = lim.s[1]; s.value = state.stroke;
    $('s-depth').value = state.depth;
  }

  function mm(v, d) { return v.toFixed(d === undefined ? 1 : d) + ' mm'; }
  function deg(v) { return v.toFixed(1) + '°'; }

  function renderReadouts() {
    var m = derived.m, lay = derived.lay;
    ['front', 'back'].forEach(function (f) {
      var info = m.faces[f], pill = $('pill-' + f), read = $('read-' + f);
      if (!info) { pill.className = 'pill none'; pill.textContent = 'no text'; read.textContent = ''; return; }
      var cls = info.ok ? 'ok' : info.readable ? 'warn' : 'bad';
      pill.className = 'pill ' + cls;
      pill.textContent = info.ok ? 'prints cleanly' : info.readable ? 'fine detail' : 'too thin to print';
      var typed = ['bar', 'top', 'bottom'].map(function (k) { return state[f][k].replace(/\s+$/, ''); }).join('\n');
      var set = ['bar', 'top', 'bottom'].map(function (k) { return lay[f].lines[k]; }).join('\n');
      read.textContent = 'Set at ' + mm(info.em) + '. Capitals ' + mm(info.cap) + ', thinnest stroke ' + mm(info.stroke, 2) + '.' +
        (typed !== set ? ' Characters the font lacks show as ?.' : '');
    });
    $('o-width').textContent = mm(state.letter_w, 0);
    $('o-stroke').textContent = mm(state.stroke);
    $('o-depth').textContent = mm(state.depth, 0);
    $('t-hfb').textContent = deg(m.tip.h_fb); $('t-hs').textContent = deg(m.tip.h_side);
    $('t-ifb').textContent = deg(m.tip.i_fb); $('t-is').textContent = deg(m.tip.i_side);

    var chips = [
      ['100 × ' + state.letter_w + ' × ' + state.depth + ' mm', ''],
      [m.filaments + (m.filaments === 1 ? ' filament' : ' filaments'), ''],
      ['about ' + Math.round(m.mass_g[0]) + '–' + Math.round(m.mass_g[1]) + ' g', ''],
      ['tips past ' + deg(m.tip.h_fb), m.tip.h_fb < 12 ? 'is-bad' : m.tip.h_fb < 14 ? 'is-warn' : '']
    ];
    var box = $('chips'); box.textContent = '';
    chips.forEach(function (c) {
      var s = document.createElement('span'); s.className = 'chip ' + c[1]; s.textContent = c[0]; box.appendChild(s);
    });

    var notes = ['Print it on its back with the front face up. No supports: every wall is vertical and the bed-side rim is a 45° chamfer.'];
    if (m.filaments > 1) {
      notes.push(m.filaments + ' filaments: the body and ' + (m.filaments - 1) + ' lettering ' +
        (m.filaments === 2 ? 'colour' : 'colours') + '. Colour changes happen only in the top 0.6 mm.');
    } else notes.push('One filament for the whole part.');
    if (m.faces.front) {
      notes.push('Thinnest front stroke is ' + mm(m.faces.front.stroke, 2) + '. Two passes of a 0.4 mm nozzle need 0.8 mm.');
    }
    if (m.faces.back) notes.push('The back lettering is engraved into the first layers, so a smooth plate keeps it crisp.');
    notes.push('About ' + Math.round(m.mass_g[0]) + ' to ' + Math.round(m.mass_g[1]) + ' g of PLA at 3 walls and 15 % infill.');
    var ul = $('print'); ul.textContent = '';
    notes.forEach(function (t) { var li = document.createElement('li'); li.textContent = t; ul.appendChild(li); });

    $('spec').textContent = JSON.stringify(derived.spec);
  }

  function refresh() {
    var lay = H.layout(state);
    derived = { lay: lay, m: H.metrics(state, lay), spec: H.buildSpec(state) };
    renderReadouts();
    if (view) view.rebuild(); else renderFlat();
    persistLocal();
  }

  // ---- hand-off ----------------------------------------------------------

  var statusEl = $('status');
  function say(text, cls) { statusEl.textContent = text; statusEl.className = 'status ' + (cls || ''); }
  function when(iso) {
    var d = new Date(iso);
    return isNaN(d) ? '' : d.toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  }

  var dbReady = (window.claude && typeof window.claude.use === 'function') ?
    Promise.resolve(window.claude.use('db')).catch(function () { return null; }) : Promise.resolve(null);

  dbReady.then(function (db) {
    if (!db) return null;
    return db.doc(DOC_PATH).get();
  }).then(function (snap) {
    if (!snap || !snap.exists) return;
    var data = snap.data() || {}, saved = null;
    try { saved = clean(JSON.parse(data.state)); } catch (e) { saved = null; }
    if (!saved) return;
    if (!hadLocal && !touched) { state = saved; syncControls(); refresh(); }
    say('Last saved for Claude: ' + H.PRESETS[saved.preset].label + ', ' + when(data.savedAt) + '.', 'ok');
  }).catch(function () { /* a page that cannot read still works */ });

  $('save').addEventListener('click', function () {
    var btn = this, spec = H.buildSpec(state);
    btn.disabled = true; say('Saving…');
    dbReady.then(function (db) {
      if (!db) throw new Error('unavailable');
      return db.doc(DOC_PATH).set({
        savedAt: new Date().toISOString(), preset: state.preset,
        state: JSON.stringify(state), spec: JSON.stringify(spec)
      });
    }).then(function () {
      say('Saved. Tell Claude the design is ready and it will build the script from this.', 'ok');
    }).catch(function () {
      say('This view could not save. Use Copy spec and paste it into the chat instead.', 'bad');
    }).then(function () { btn.disabled = false; });
  });

  $('copy').addEventListener('click', function () {
    var text = JSON.stringify(H.buildSpec(state)), pre = $('spec');
    function manual() {
      pre.parentNode.open = true;
      var r = document.createRange(); r.selectNodeContents(pre);
      var sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(r);
      say('Copying is blocked here. The spec is selected below: copy it with Ctrl or Cmd + C.', 'bad');
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { say('Spec copied. Paste it into the chat.', 'ok'); }, manual);
    } else manual();
  });

  // ---- flat fallback -------------------------------------------------------

  var poseIsI = false;
  function renderFlat() {
    var rot = poseIsI ? ' style="transform:rotate(90deg)"' : '';
    $('flat').innerHTML = ['front', 'back'].map(function (f) {
      return '<figure><div' + rot + '>' + faceSvg(state, f, f + ' face') + '</div><figcaption>' +
        (f === 'front' ? 'Front' : 'Back') + '</figcaption></figure>';
    }).join('');
  }

  // ---- 3D preview ----------------------------------------------------------

  function makeView() {
    var T = window.THREE, canvas = $('view'), stage = $('stage');
    if (!T) return null;
    var renderer;
    try { renderer = new T.WebGLRenderer({ canvas: canvas, antialias: true }); } catch (e) { return null; }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputEncoding = T.sRGBEncoding;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = T.PCFSoftShadowMap;

    var scene = new T.Scene();
    var camera = new T.PerspectiveCamera(26, 1, 20, 3000);
    scene.add(new T.HemisphereLight(0xffffff, 0x8f96a0, 0.62));
    var key = new T.DirectionalLight(0xffffff, 0.9);
    key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0008; key.shadow.radius = 6;
    var sc = key.shadow.camera; sc.left = -170; sc.right = 170; sc.top = 170; sc.bottom = -170; sc.near = 40; sc.far = 900;
    scene.add(key); scene.add(key.target);
    var fill = new T.DirectionalLight(0xffffff, 0.3); scene.add(fill);
    var groundMat = new T.ShadowMaterial({ opacity: 0.2 });
    var ground = new T.Mesh(new T.PlaneGeometry(2400, 2400), groundMat);
    ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
    var model = new T.Group(); scene.add(model);

    var az = 0.4, el = 0.22, zoom = 1, azTo = az, elTo = el;
    var poseT = 0, poseTo = 0, poseFrom = 0, poseStart = 0, dirty = true, running = false;

    function colour(h) { return new T.Color(h).convertSRGBToLinear(); }
    function v2(p) { return new T.Vector2(p[0], p[1]); }
    function inside(pt, poly) {
      var hit = false;
      for (var i = 0, j = poly.length - 1; i < poly.length; j = i++) {
        var a = poly[i], b = poly[j];
        if ((a[1] > pt[1]) !== (b[1] > pt[1]) && pt[0] < a[0] + (pt[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])) hit = !hit;
      }
      return hit;
    }

    function rebuild() {
      while (model.children.length) {
        var old = model.children.pop(); old.geometry.dispose(); old.material.dispose();
      }
      var c = H.FIXED.edge_ch, d = state.depth;
      var shape = new T.Shape(H.outlinePoly(state, 3).map(v2));
      var geo = new T.ExtrudeGeometry(shape, { depth: d - 2 * c, steps: 1, curveSegments: 1,
        bevelEnabled: true, bevelThickness: c, bevelSize: c, bevelOffset: -c, bevelSegments: 1 });
      geo.translate(0, 0, c - d / 2);
      var body = new T.Mesh(geo, new T.MeshStandardMaterial({ color: colour(state.colours.body), roughness: 0.66, metalness: 0 }));
      body.castShadow = true; body.receiveShadow = true; model.add(body);

      var groups = {};
      derived.lay.front.glyphs.concat(derived.lay.back.glyphs).forEach(function (g) {
        var k = g.f + '|' + glyphColour(state, g);
        (groups[k] = groups[k] || []).push(g);
      });
      Object.keys(groups).forEach(function (k) {
        var face = k.split('|')[0], fillHex = k.split('|')[1], shapes = [];
        groups[k].forEach(function (g) {
          var polys = H.glyphPolys(g);
          polys.forEach(function (o) {
            if (o.d % 2) return;
            var sh = new T.Shape(o.p.map(v2));
            polys.forEach(function (hp) {
              if (hp.d === o.d + 1 && inside(hp.p[0], o.p)) sh.holes.push(new T.Path(hp.p.map(v2)));
            });
            shapes.push(sh);
          });
        });
        var inlay = face === 'front' && state.front.finish === 'inlay';
        var mesh = new T.Mesh(new T.ShapeGeometry(shapes, 1), new T.MeshStandardMaterial({
          color: colour(fillHex), roughness: inlay ? 0.6 : 0.9, metalness: 0, side: T.DoubleSide,
          polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
        mesh.position.z = (face === 'front' ? 1 : -1) * (d / 2 + 0.03);
        mesh.receiveShadow = true; model.add(mesh);
      });
      dirty = true; kick();
    }

    function ease(t) { return t * t * (3 - 2 * t); }

    function place() {
      var h = H.FIXED.letter_h / 2, w = state.letter_w / 2, t = ease(poseT), th = -t * Math.PI / 2;
      // tip over the right foot, sliding back so the part stays in frame
      var cx = -w, cy = h;
      model.position.set(w + cx * Math.cos(th) - cy * Math.sin(th) - t * (w + h), cx * Math.sin(th) + cy * Math.cos(th), 0);
      model.rotation.z = th;
      var ty = (h + (w - h) * t) * 0.9;
      var aspect = camera.aspect, tan = Math.tan(13 * Math.PI / 180);
      var dist = Math.max(72 / tan, 84 / (aspect * tan)) * zoom;
      camera.position.set(dist * Math.sin(az) * Math.cos(el), ty + dist * Math.sin(el), dist * Math.cos(az) * Math.cos(el));
      camera.lookAt(0, ty, 0);
      // the lights ride with the camera so whichever face is in view is lit
      key.position.set(420 * Math.sin(az - 0.75), 430, 420 * Math.cos(az - 0.75)); key.target.position.set(0, 40, 0);
      fill.position.set(300 * Math.sin(az + 1.0), 120, 300 * Math.cos(az + 1.0));
    }

    function frame(now) {
      running = false;
      var moving = false;
      if (poseT !== poseTo) {
        var k = reduceMotion ? 1 : Math.min(1, (now - poseStart) / 750);
        poseT = poseFrom + (poseTo - poseFrom) * k;
        if (k >= 1) poseT = poseTo; else moving = true;
      }
      if (Math.abs(az - azTo) > 1e-3 || Math.abs(el - elTo) > 1e-3) {
        if (reduceMotion) { az = azTo; el = elTo; } else { az += (azTo - az) * 0.2; el += (elTo - el) * 0.2; moving = true; }
      } else { az = azTo; el = elTo; }
      place();
      renderer.render(scene, camera);
      dirty = false;
      if (moving) kick();
    }
    function kick() { if (!running) { running = true; requestAnimationFrame(frame); } }

    function resize() {
      var w = stage.clientWidth, h = stage.clientHeight;
      if (!w || !h) return;
      renderer.setSize(w, h, false);
      camera.aspect = w / h; camera.updateProjectionMatrix();
      kick();
    }
    function theme() {
      var cs = getComputedStyle(document.documentElement), bg = cs.getPropertyValue('--stage').trim() || '#d3d9df';
      renderer.setClearColor(new T.Color(bg), 1);
      var c = new T.Color(bg);
      groundMat.opacity = (c.r + c.g + c.b) / 3 < 0.5 ? 0.34 : 0.2;
      kick();
    }

    if (window.ResizeObserver) new ResizeObserver(resize).observe(stage); else window.addEventListener('resize', resize);
    if (window.matchMedia) {
      var mq = matchMedia('(prefers-color-scheme: dark)');
      if (mq.addEventListener) mq.addEventListener('change', theme); else if (mq.addListener) mq.addListener(theme);
    }
    if (window.MutationObserver) new MutationObserver(theme).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

    var drag = null;
    canvas.addEventListener('pointerdown', function (e) {
      drag = { x: e.clientX, y: e.clientY, touch: e.pointerType === 'touch' };
      if (canvas.setPointerCapture) { try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* not capturable */ } }
    });
    canvas.addEventListener('pointermove', function (e) {
      if (!drag) return;
      azTo = az = az - (e.clientX - drag.x) * 0.008;
      if (!drag.touch) elTo = el = Math.min(1.25, Math.max(-0.12, el + (e.clientY - drag.y) * 0.006));
      drag.x = e.clientX; drag.y = e.clientY; kick();
    });
    ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (n) { canvas.addEventListener(n, function () { drag = null; }); });
    canvas.addEventListener('wheel', function (e) {
      e.preventDefault();
      zoom = Math.min(1.7, Math.max(0.55, zoom * Math.exp(e.deltaY * 0.0012))); kick();
    }, { passive: false });
    canvas.addEventListener('keydown', function (e) {
      var step = { ArrowLeft: [0.2, 0], ArrowRight: [-0.2, 0], ArrowUp: [0, 0.12], ArrowDown: [0, -0.12] }[e.key];
      if (!step) return;
      e.preventDefault();
      azTo += step[0]; elTo = Math.min(1.25, Math.max(-0.12, elTo + step[1])); kick();
    });

    theme(); resize();
    return {
      rebuild: rebuild,
      pose: function (toI) { poseFrom = poseT; poseTo = toI ? 1 : 0; poseStart = performance.now(); kick(); },
      look: function (name) {
        var turn = Math.round(az / (2 * Math.PI)) * 2 * Math.PI;
        if (name === 'front') { azTo = turn; elTo = 0.05; }
        else if (name === 'back') { azTo = turn + Math.PI; elTo = 0.05; }
        else { azTo = turn + 0.4; elTo = 0.22; }
        zoom = 1; kick();
      }
    };
  }

  var view = makeView();
  if (!view) {
    $('stage').classList.add('is-flat');
    $('hint').textContent = 'The 3D preview could not start here, so the two faces are shown flat.';
    Array.prototype.forEach.call(document.querySelectorAll('[data-view]'), function (b) { b.disabled = true; });
  }

  function setPose(toI) {
    poseIsI = toI;
    $('pose-h').setAttribute('aria-pressed', toI ? 'false' : 'true');
    $('pose-i').setAttribute('aria-pressed', toI ? 'true' : 'false');
    if (view) view.pose(toI); else renderFlat();
  }
  $('pose-h').addEventListener('click', function () { setPose(false); });
  $('pose-i').addEventListener('click', function () { setPose(true); });
  Array.prototype.forEach.call(document.querySelectorAll('[data-view]'), function (b) {
    b.addEventListener('click', function () { if (view) view.look(b.dataset.view); });
  });

  syncControls();
  refresh();
})();
