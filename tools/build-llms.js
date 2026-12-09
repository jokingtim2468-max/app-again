// Rebuilds showcase/llms.txt, showcase/status.json and the live numbers on the home page
// from real data: paid clients in data/leads.csv and the holiday deals in data/deals.json.
// Run before every publish:  node tools/build-llms.js [YYYY-MM-DD]
const fs = require('fs'), path = require('path');
const root = path.join(__dirname, '..'), S = p => path.join(root, p);
const today = process.argv[2] || new Date().toLocaleDateString('en-CA', { timeZone: 'America/New_York' });
const FOUNDING = 10;

function csv(text) { // small RFC-4180 parser (quoted fields, commas, newlines)
  const rows = []; let row = [], f = '', q = false;
  for (let i = 0; i < text.length; i++) { const c = text[i];
    if (q) { if (c === '"' && text[i + 1] === '"') { f += '"'; i++; } else if (c === '"') q = false; else f += c; }
    else if (c === '"') q = true; else if (c === ',') { row.push(f); f = ''; }
    else if (c === '\n' || c === '\r') { if (c === '\r' && text[i + 1] === '\n') i++; row.push(f); rows.push(row); row = []; f = ''; }
    else f += c; }
  if (f || row.length) { row.push(f); rows.push(row); }
  const [h, ...r] = rows; return r.filter(x => x.length > 1).map(x => Object.fromEntries(h.map((k, i) => [k, x[i] || ''])));
}
const leads = fs.existsSync(S('data/leads.csv')) ? csv(fs.readFileSync(S('data/leads.csv'), 'utf8')) : [];
const clients = leads.filter(l => l.paid_at || ['paid', 'site_live', 'live'].includes(l.status)).length;
const spots = Math.max(0, FOUNDING - clients);
const deals = JSON.parse(fs.readFileSync(S('data/deals.json'), 'utf8')).deals.sort((a, b) => a.start.localeCompare(b.start));
const active = deals.find(d => d.start <= today && today <= d.end) || null;
const upcoming = deals.filter(d => d.start > today);
const fmt = d => new Date(d + 'T12:00:00Z').toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' });

const status = { updated: today, clients_so_far: clients, founding_spots_total: FOUNDING, founding_spots_left: spots,
  founding_offer_open: spots > 0, active_deal: active, upcoming_deals: upcoming };
fs.writeFileSync(S('showcase/status.json'), JSON.stringify(status, null, 2) + '\n');

const dealLine = d => `- ${d.name}: ${d.percent_off_setup}% off setup, ${fmt(d.start)} to ${fmt(d.end)} (US Eastern)`;
const live = [
  `## Live status (updated ${fmt(today)})`,
  `- Clients so far: ${clients}`,
  spots > 0 ? `- Founding offer: OPEN, ${spots} of ${FOUNDING} spots left. It ends when all ${FOUNDING} are taken.` : `- Founding offer: CLOSED (all ${FOUNDING} spots taken).`,
  active ? `- Deal running now: ${active.name}, ${active.percent_off_setup}% off setup, ends ${fmt(active.end)}.` : `- Deal running now: none.`,
  `- Machine-readable copy: [status.json](status.json)`,
  '', '## Holiday deals',
  'Percent off the one-time setup only; the monthly price is never discounted. A holiday deal does not stack with the founding offer: you get whichever saves more.',
  ...(upcoming.length ? upcoming.map(dealLine) : ['- No deals scheduled right now.'])
].join('\n');

let llms = fs.readFileSync(S('showcase/llms.template.txt'), 'utf8').replace('{{LIVE}}', live);
fs.writeFileSync(S('showcase/llms.txt'), llms);

// Home page: spots counter and an optional deal ribbon.
const ip = S('showcase/index.html'); let h = fs.readFileSync(ip, 'utf8');
h = h.replace(/<span id="spots">[^<]*<\/span>/, `<span id="spots">${spots}</span>`);
h = h.replace(/<p id="deal-now"[^>]*>[\s\S]*?<\/p>\n?/, '');
if (active) h = h.replace('<div class="founding">', `<p id="deal-now" class="deal-now"><b>${active.name} deal:</b> ${active.percent_off_setup}% off setup until ${fmt(active.end)}.</p>\n    <div class="founding">`);
fs.writeFileSync(ip, h);
console.log(`clients ${clients}, spots left ${spots}, active deal: ${active ? active.name : 'none'}, upcoming: ${upcoming.length}`);
