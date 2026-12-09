// Fails if any sample site still has a bracket placeholder like [price] or {{x}}.
// Usage: node tools/check-placeholders.js [dir ...]   (default: examples showcase/work)
const fs = require('fs'), path = require('path');
const dirs = process.argv.slice(2).length ? process.argv.slice(2) : ['examples', 'showcase/work'];
const re = /\[[A-Za-z][A-Za-z ,'/-]{1,40}\]|\{\{[^}]*\}\}/g;
let bad = 0;
function walk(d) {
  for (const f of fs.readdirSync(d)) {
    const p = path.join(d, f), s = fs.statSync(p);
    if (s.isDirectory()) { if (f !== 'node_modules') walk(p); continue; }
    if (!/\.html$/.test(f)) continue;
    const text = fs.readFileSync(p, 'utf8').replace(/<script[\s\S]*?<\/script>/g, '');
    for (const m of text.matchAll(re)) { bad++; console.log(`FAIL ${p}: ${m[0]}`); }
  }
}
dirs.forEach(walk);
console.log(bad ? `${bad} placeholder(s) found` : 'PASS no placeholders');
process.exit(bad ? 1 : 0);
