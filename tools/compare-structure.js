// Fails when a site's home page looks built from the same skeleton as another site.
// Usage: node tools/compare-structure.js <site-dir> [<sites-parent-dir>=examples]
const fs = require('fs'), path = require('path');
const site = path.resolve(process.argv[2]), parent = path.resolve(process.argv[3] || 'examples');
const BANNED = ['band', 'hook', 'pin', 'h-wrap', 'numbers', 'frost', 'marquee'];
function shape(dir) {
  const f = path.join(dir, 'index.html'); if (!fs.existsSync(f)) return null;
  const html = fs.readFileSync(f, 'utf8');
  const secs = [...html.matchAll(/<section\b([^>]*)>/g)].map(m => ((m[1].match(/class="([^"]*)"/) || [, ""])[1]).split(/\s+/).filter(Boolean));
  const css = ['style.css', 'home.css'].map(n => path.join(dir, n)).filter(fs.existsSync).map(p => fs.readFileSync(p, 'utf8')).join('\n');
  const sels = new Set([...css.matchAll(/(^|\})\s*([^{}@]+)\{/g)].map(m => m[2].trim()));
  return { seq: secs.map(c => c[0] || '-').join(' '), classes: secs.flat(), sels };
}
const me = shape(site); let fails = [];
if (!me) { console.log('no index.html in ' + site); process.exit(2); }
const banned = BANNED.filter(b => me.classes.includes(b));
if (banned.length) fails.push(`uses the shared template section classes: ${banned.join(', ')}`);
for (const d of fs.readdirSync(parent)) {
  const other = path.join(parent, d); if (path.resolve(other) === site || !fs.statSync(other).isDirectory()) continue;
  const o = shape(other); if (!o) continue;
  if (o.seq && o.seq === me.seq) fails.push(`same section order as ${d}: ${me.seq}`);
  const shared = [...me.sels].filter(s => o.sels.has(s)).length, sim = me.sels.size ? shared / me.sels.size : 0;
  if (sim > .5) fails.push(`${Math.round(sim * 100)}% of its CSS selectors are also in ${d}`);
}
console.log(fails.length ? 'FAIL\n- ' + fails.join('\n- ') : 'PASS: structure is its own');
process.exit(fails.length ? 1 : 0);
