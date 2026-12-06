/* Write spec.json for one of the page's presets, laid out by the same code
 * the page runs. Usage: node tools/default_spec.js [preset] [out.json] */
const fs = require('fs');
const path = require('path');
const here = path.resolve(__dirname, '..');
const H = require(path.join(here, 'design', 'core.js'));
H.init(JSON.parse(fs.readFileSync(path.join(here, 'glyphs.json'), 'utf8')));
const preset = process.argv[2] || 'decrement';
if (!H.PRESETS[preset]) throw new Error('unknown preset ' + preset + ' (have ' + Object.keys(H.PRESETS).join(', ') + ')');
const out = process.argv[3] || path.join(here, 'spec.json');
const spec = H.buildSpec(H.defaultState(preset));
fs.writeFileSync(out, JSON.stringify(spec) + '\n');
console.log('wrote', out, '-', preset + ',', spec.glyphs.length, 'glyphs,', spec.outline.segs.length, 'outline segments');
