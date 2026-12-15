/* Studio admin desk: sign-in (password + authenticator + emailed code), tickets, customers, payments, activity log.
   Every value from the server or the user is shown with textContent, never as HTML.
   When /api isn't reachable (opened as a file, or a static preview), it runs as a labeled sample with made-up data. */
const $ = id => document.getElementById(id), $$ = s => [...document.querySelectorAll(s)];
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
const VIEWS = ['v-signin', 'v-mailcode', 'v-forgot', 'v-set', 'v-enroll', 'v-desk'];
function show(id) { VIEWS.forEach(v => { $(v).hidden = v !== id; }); const f = $(id).querySelector('input'); if (f && id !== 'v-desk') setTimeout(() => f.focus(), 0); }
function say(id, msg) { const e = $(id); e.textContent = msg || ''; e.hidden = !msg; }
let DEMO = false, setToken = '', newPw = '', loginTicket = '';

/* ---------- server calls ---------- */
async function api(path, body, method = 'POST') {
  const r = await fetch('/api/' + path, { method, credentials: 'same-origin', headers: method === 'POST' ? { 'content-type': 'application/json' } : {}, body: method === 'POST' ? JSON.stringify(body || {}) : undefined });
  if (r.status === 401 && path !== 'admin/login' && path !== 'admin/me' && !$('v-desk').hidden) { show('v-signin'); say('si-err', 'Your session ended. Please sign in again.'); throw new Error('signed out'); }
  const ct = r.headers.get('content-type') || '';
  const data = ct.includes('json') ? await r.json().catch(() => ({})) : await r.blob();
  if (!r.ok) { const e = new Error(data && data.error || ('The desk server answered with an error (HTTP ' + r.status + '). Nothing was saved. Try again; if it repeats, check the worker log.')); e.status = r.status; throw e; }
  return data;
}
const fail = (id) => e => { if (e.message !== 'signed out') say(id, e.status === 429 ? e.message : e.message || "We couldn't reach the server. Check your connection and try again."); };

/* ---------- sample data (made up; same fictional businesses as the client sample) ---------- */
const H = 3600e3, NOW = Date.now();
const SAMPLE = {
  customers: [
    { id: 'c1', business: 'Bayside Lawn Co.', owner: 'Dana', city: 'Fort Myers, FL', plan: 'starter', paid: true, status: 'active', email: 'd***@baysidelawnco.com', site: 'https://baysidelawnco.com', demo: 'work/lawn-care/index.html', bio: 'Weekly mowing and palm trimming across south Fort Myers. Two crews, family run since 2014.' },
    { id: 'c2', business: 'Seagrape Haul & Clear', owner: 'Marcus', city: 'Naples, FL', plan: 'pro', paid: true, status: 'active', email: 'm***@seagrapehaul.com', site: 'https://seagrapehaul.com', demo: 'work/junk-removal/index.html', bio: 'Same-day junk removal and storm cleanup. Books most jobs from the site form.' },
    { id: 'c3', business: 'Cypress Line Plumbing', owner: 'Rosa', city: 'Orlando, FL', plan: 'plus', paid: true, status: 'payment_failed', email: 'r***@cypressline.com', site: 'https://cypresslineplumbing.com', demo: 'work/plumbing/index.html', bio: 'Licensed plumber, repipes and water heaters. Card on file was declined Dec 2.' },
    { id: 'c4', business: 'Gulf Glaze Coatings', owner: 'Theo', city: 'Sarasota, FL', plan: 'pro', paid: false, status: 'pending', email: 't***@gulfglaze.com', site: '', demo: 'work/ceramic-coating/index.html', bio: 'Ceramic coating for cars and boats. Bank payment still clearing.' }],
  tickets: [
    { id: 'SEAGRAPE-7KQ2-M9XD', customer: 'c2', plan: 'pro', at: NOW - 95 * 60e3, due_at: NOW - 35 * 60e3, status: 'Open', subject: "Something's broken: Booking form", answers: [['What happens?', "A button or form doesn't work"], ['How soon?', "Now. Customers can't reach me"]], thread: [{ who: 'client', text: 'The booking form spins and never sends. Got two calls asking about it.', at: NOW - 95 * 60e3 }] },
    { id: 'GULF-H3TR-8WPA', customer: 'c4', plan: 'pro', at: NOW - 40 * 60e3, due_at: NOW + 20 * 60e3, status: 'Open', subject: 'Change words or photos: Home page', answers: [['What should change?', 'New boat photo at the top, the one from the marina job']], thread: [{ who: 'client', text: 'Photo is in the shared folder, named marina-final.jpg.', at: NOW - 40 * 60e3 }] },
    { id: 'CYPRESS-2NVB-QX4K', customer: 'c3', plan: 'plus', at: NOW - 5 * H, due_at: NOW + 19 * H, status: 'Open', subject: 'Add something new: Home page', answers: [['Tell us what you have in mind.', 'A banner that says we now do tankless heaters']], thread: [{ who: 'client', text: 'Wording is fine as long as it says tankless.', at: NOW - 5 * H }, { who: 'studio', internal: true, text: 'Card declined on Dec 2. Mention billing when replying.', at: NOW - 4 * H }] },
    { id: 'BAYSIDE-9RMC-4TJE', customer: 'c1', plan: 'starter', at: NOW - 6 * 24 * H, due_at: null, status: 'Closed', subject: 'Change words or photos: Services', answers: [['What should change?', 'Add "palm trimming" to the list']], thread: [{ who: 'client', text: 'Please add palm trimming.', at: NOW - 6 * 24 * H }, { who: 'studio', text: 'Done. "Palm trimming" is now on your services page.', at: NOW - 6 * 24 * H + 3 * H }] },
    { id: 'CYPRESS-6PWD-ZH7M', customer: 'c3', plan: 'plus', at: NOW - 2 * 24 * H, due_at: null, status: 'Closed', subject: 'Billing or plan', answers: [], thread: [{ who: 'client', text: 'How do I update my card?', at: NOW - 2 * 24 * H }, { who: 'studio', text: 'Use "Plan and billing" in your account. It opens Stripe\'s secure page.', at: NOW - 2 * 24 * H + H }] }],
  payments: [
    { kind: 'paid', ref: 'L-BAYSIDE', at: NOW - 24 * H, amount: 26000, detail: 'Starter, founding setup + first month' },
    { kind: 'paid', ref: 'L-SEAGRAPE', at: NOW - 3 * 24 * H, amount: 46900, detail: 'Pro, founding setup + first month' },
    { kind: 'status', ref: 'L-CYPRESS', at: NOW - 8 * 24 * H, status: 'payment_failed', detail: 'invoice.payment_failed' },
    { kind: 'pending', ref: 'L-GULFGLAZE', at: NOW - 2 * H, detail: 'Bank payment processing' },
    { kind: 'rejected', ref: 'evt_1Q8xSample', at: NOW - 30 * H, reason: 'amount', detail: 'checkout.session.completed, amount did not match the plan' }],
  log: [
    ['admin@a91c3f', 'admin.signin', 'ok', { }, 3], ['admin@a91c3f', 'session.create', 'ok', { kind: 'admin' }, 3],
    ['anon@5be012', 'admin.signin', 'fail', { email: 'o***@studio.example', reason: 'wrong_password' }, 26],
    ['anon@5be012', 'rate_limit', 'fail', { route: 'admin/login' }, 25], ['client:7f3a9c@0c11aa', 'ticket.create', 'ok', { id: 'SEAGRAPE-7KQ2-M9XD' }, 95],
    ['stripe@3e9d21', 'webhook', 'accepted', { type: 'checkout.session.completed' }, 24 * 60], ['stripe@3e9d21', 'webhook', 'rejected', { type: 'checkout.session.completed', reason: 'amount' }, 30 * 60],
    ['anon@77d0e4', 'origin.reject', 'fail', { route: 'checkout' }, 50 * 60], ['admin@a91c3f', 'admin.ticket.reply', 'ok', { id: 'BAYSIDE-9RMC-4TJE', emailed: true }, 6 * 24 * 60 - 180]]
    .map(([actor, type, result, detail, min]) => ({ at: new Date(NOW - min * 60e3).toISOString(), actor, type, result, detail }))
};
const custById = id => SAMPLE.customers.find(c => c.id === id);
function sampleTicket(t) { const c = custById(t.customer) || {}; return { ...t, business: c.business, email: c.email, overdue: !!(t.status === 'Open' && t.due_at && t.due_at < Date.now()) }; }

/* ---------- small formatters ---------- */
const PLAN = { starter: 'Starter', plus: 'Plus', pro: 'Pro' };
function ago(t) { const m = Math.round((Date.now() - t) / 60e3); return m < 60 ? m + ' min ago' : m < 1440 ? Math.round(m / 60) + ' h ago' : Math.round(m / 1440) + ' days ago'; }
function dueText(t) { if (t.status !== 'Open' || !t.due_at) return ago(t.at); const left = Math.round((t.due_at - Date.now()) / 60e3);
  return left <= 0 ? 'Overdue by ' + (-left < 60 ? -left + ' min' : Math.round(-left / 60) + ' h') : (left < 60 ? left + ' min' : Math.round(left / 60) + ' h') + ' left to answer'; }
const when = iso => iso ? new Date(iso).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) : '';
const money = c => typeof c === 'number' ? '$' + (c / 100).toFixed(2) : '';
const STATUS = { active: 'Paid, plan active', pending: 'Payment processing', payment_failed: 'Payment failed', canceled: 'Canceled' };
function stateText(c) { return c.status ? STATUS[c.status] || c.status : c.paid ? 'Paid' : 'Not paid yet'; }
function initials(name) { return String(name || '?').replace(/[^A-Za-z ]/g, '').split(/\s+/).filter(Boolean).slice(0, 2).map(w => w[0].toUpperCase()).join('') || '?'; }
function avatar(c, big) { const a = el('div', 'avatar' + (big ? ' big' : '')); a.setAttribute('aria-hidden', 'true');
  if (!DEMO && c.has_logo) { const i = el('img'); i.alt = ''; i.src = '/api/admin/logo/' + encodeURIComponent(c.id); i.onerror = () => { i.remove(); a.textContent = initials(c.business); }; a.append(i); }
  else a.textContent = initials(c.business); return a; }
// Only http(s) links (or the sample's own demo pages) ever become clickable.
function safeHref(u) { const s = String(u || ''); if (DEMO && /^work\/[a-z-]+\/index\.html$/.test(s)) return s;
  try { const x = new URL(s); return x.protocol === 'https:' || x.protocol === 'http:' ? x.href : ''; } catch { return ''; } }

/* ---------- desk tabs ---------- */
function tab(name) { $$('.tabs button').forEach(b => b.toggleAttribute('aria-current', b.dataset.tab === name));
  $$('[data-pane]').forEach(s => { s.hidden = s.dataset.pane !== name; }); say('desk-err', '');
  if (name === 'tickets') loadTickets(); if (name === 'customers') loadCustomers(); if (name === 'payments') loadPayments(); if (name === 'log') loadLog(); }
$$('.tabs button').forEach(b => { b.onclick = () => tab(b.dataset.tab); });

/* ---------- tickets ---------- */
let filter = 'open', current = null;
$$('#tfilter button').forEach(b => { b.onclick = () => { filter = b.dataset.f; $$('#tfilter button').forEach(x => x.setAttribute('aria-pressed', x === b)); loadTickets(); }; });
function ticketRow(t) {
  const r = el('div', 'trow arow' + (t.overdue ? ' overdue' : ''));
  const open = el('button', 'tsub'); open.type = 'button'; open.append(el('span', 'mono tid', t.id), el('b', null, t.subject)); open.onclick = () => openTicket(t.id);
  const cust = el('button', 'link custlink', t.business || 'Customer'); cust.type = 'button'; cust.onclick = () => openProfile(t.customer);
  r.append(open, cust, el('span', 'st ' + t.status.toLowerCase(), t.overdue ? 'Overdue' : t.status), el('span', 'fine' + (t.overdue ? ' due' : ''), dueText(t)));
  return r;
}
async function loadTickets() {
  $('tview').hidden = true; const box = $('tlist'); box.hidden = false; box.replaceChildren(el('p', 'fine', 'Loading tickets…'));
  try {
    let list;
    if (DEMO) { list = SAMPLE.tickets.map(sampleTicket).filter(t => filter === 'all' || (filter === 'open' && t.status === 'Open') || (filter === 'closed' && t.status === 'Closed') || (filter === 'overdue' && t.overdue)).sort((a, b) => b.overdue - a.overdue || b.at - a.at); }
    else list = (await api('admin/tickets', { filter })).tickets;
    box.replaceChildren(...list.map(ticketRow));
    if (!list.length) box.append(el('p', 'empty', filter === 'overdue' ? 'Nothing overdue. Every open ticket is inside its answer window.' : filter === 'open' ? 'No open tickets. Clients are happy, or quiet.' : 'No tickets here yet.'));
    if (filter === 'open') $('openN').textContent = list.length;
  } catch (e) { box.replaceChildren(); fail('desk-err')(e); }
}
function drawTicket(t) {
  current = t; $('tlist').hidden = true; $('tview').hidden = false;
  $('vid').textContent = t.id; $('vsub').textContent = t.subject; $('vcust').textContent = t.business || 'Customer'; $('vcust').onclick = () => openProfile(t.customer);
  $('vplan').textContent = PLAN[t.plan] || t.plan; $('vstatus').textContent = t.overdue ? 'Overdue' : t.status; $('vstatus').className = 'st ' + t.status.toLowerCase(); $('vdue').textContent = dueText(t);
  const d = $('vans'); d.replaceChildren(); (t.answers || []).forEach(([q, a]) => d.append(el('dt', null, q), el('dd', null, a)));
  const th = $('vthread'); th.replaceChildren();
  (t.thread || []).forEach(m => { const x = el('div', 'msg' + (m.internal ? ' note' : m.who === 'client' ? ' from-client' : ''));
    x.append(el('b', null, m.internal ? 'Internal note (client never sees this)' : m.who === 'client' ? (t.business || 'Client') : 'Vanside Sites'), el('span', 'fine', ' ' + when(new Date(m.at).toISOString())), el('p', null, m.text)); th.append(x); });
  if (!(t.thread || []).length) th.append(el('p', 'fine', 'No messages yet. The guided answers above are all the client sent.'));
  $('btoggle').textContent = t.status === 'Open' ? 'Close ticket' : 'Reopen ticket'; say('rok', '');
}
async function openTicket(id) {
  tab('tickets'); say('desk-err', '');
  try { drawTicket(DEMO ? sampleTicket(SAMPLE.tickets.find(t => t.id === id)) : (await api('admin/ticket', { id })).ticket); }
  catch (e) { fail('desk-err')(e); }
}
$('vclose').onclick = loadTickets;
async function act(kind) {
  const text = $('rtext').value.trim();
  if ((kind === 'reply' || kind === 'note') && !text) { say('desk-err', 'Write something in the box first.'); return; }
  try {
    if (DEMO) { const t = SAMPLE.tickets.find(x => x.id === current.id);
      if (kind === 'reply') t.thread.push({ who: 'studio', text, at: Date.now() }); if (kind === 'note') t.thread.push({ who: 'studio', internal: true, text, at: Date.now() });
      if (kind === 'close') t.status = 'Closed'; if (kind === 'reopen') t.status = 'Open'; drawTicket(sampleTicket(t)); }
    else { const r = await api('admin/' + kind, { id: current.id, text, email: kind === 'reply' && $('rmail').checked }); drawTicket(r.ticket); }
    if (kind === 'reply' || kind === 'note') $('rtext').value = '';
    say('rok', kind === 'reply' ? ($('rmail').checked ? (DEMO ? 'Reply saved. (Sample: no email sent.)' : 'Reply saved and emailed.') : 'Reply saved. The client sees it in their account.') : kind === 'note' ? 'Note saved. Only you can see it.' : kind === 'close' ? 'Ticket closed.' : 'Ticket reopened.');
  } catch (e) { fail('desk-err')(e); }
}
$('f-reply').onsubmit = e => { e.preventDefault(); act('reply'); };
$('bnote').onclick = () => act('note');
$('btoggle').onclick = () => act(current && current.status === 'Open' ? 'close' : 'reopen');

/* ---------- customers + profile ---------- */
function custRow(c) {
  const b = el('button', 'crow'); b.type = 'button'; b.onclick = () => openProfile(c.id);
  const txt = el('span', 'cname'); txt.append(el('b', null, c.business), el('span', 'fine', [c.owner, c.city].filter(Boolean).join(', ') || 'No owner or city on file'));
  b.append(avatar(c), txt, el('span', 'pill', PLAN[c.plan] || c.plan || ''), el('span', 'cstate ' + (c.status || (c.paid ? 'active' : 'unpaid')), stateText(c)));
  return b;
}
async function loadCustomers() {
  const box = $('clist'); box.replaceChildren(el('p', 'fine', 'Loading customers…'));
  try { const list = DEMO ? SAMPLE.customers : (await api('admin/clients')).clients;
    box.replaceChildren(...list.map(custRow)); if (!list.length) box.append(el('p', 'empty', 'No customers yet. They appear here once a client account is created.')); }
  catch (e) { box.replaceChildren(); fail('desk-err')(e); }
}
let prof = null;
function drawProfile(c) {
  prof = c; $$('[data-pane]').forEach(s => { s.hidden = s.dataset.pane !== 'profile'; }); $$('.tabs button').forEach(b => b.toggleAttribute('aria-current', b.dataset.tab === 'customers'));
  $('pav').replaceWith(Object.assign(avatar(c, true), { id: 'pav' }));
  $('pbiz').textContent = c.business; $('pmeta').textContent = [c.owner && 'Owner: ' + c.owner, c.city, PLAN[c.plan] && PLAN[c.plan] + ' plan', c.email].filter(Boolean).join(' / ');
  $('pstate').textContent = stateText(c); $('pstate').className = 'cstate ' + (c.status || (c.paid ? 'active' : 'unpaid'));
  $('pbio').textContent = c.bio || 'No bio yet. Add a line about what they do and anything worth remembering.';
  for (const [id, url] of [['psite', c.site], ['pdemo', c.demo]]) { const a = $(id), h = safeHref(url); a.hidden = !h; if (h) a.href = h; else a.removeAttribute('href'); }
  $('e-owner').value = c.owner || ''; $('e-city').value = c.city || ''; $('e-bio').value = c.bio || ''; $('e-site').value = c.site || ''; $('e-demo').value = DEMO ? '' : c.demo || '';
  const tl = $('ptickets'); const ts = DEMO ? SAMPLE.tickets.filter(t => t.customer === c.id).map(sampleTicket) : c.tickets || [];
  tl.replaceChildren(...ts.sort((a, b) => b.at - a.at).map(ticketRow)); if (!ts.length) tl.append(el('p', 'empty', 'No tickets from this customer yet.'));
}
async function openProfile(id) {
  say('pok', ''); say('perr', ''); say('desk-err', '');
  try { drawProfile(DEMO ? custById(id) : (await api('admin/customer', { id })).customer); } catch (e) { fail('desk-err')(e); }
}
$('pback').onclick = () => tab('customers');
$('f-prof').onsubmit = async e => { e.preventDefault(); say('pok', ''); say('perr', '');
  const v = { owner: $('e-owner').value.trim(), city: $('e-city').value.trim(), bio: $('e-bio').value.slice(0, 600), site: $('e-site').value.trim(), demo: $('e-demo').value.trim() };
  for (const k of ['site', 'demo']) if (v[k] && !/^https?:\/\//i.test(v[k])) { say('perr', 'Links must start with https:// or http://.'); return; }
  try { if (DEMO) { Object.assign(prof, v, { demo: v.demo || prof.demo }); drawProfile(prof); } else drawProfile((await api('admin/customer-update', { id: prof.id, ...v })).customer);
    say('pok', DEMO ? 'Saved. (Sample: only in this browser tab.)' : 'Profile saved.'); } catch (er) { fail('perr')(er); } };
$('f-logo').onsubmit = async e => { e.preventDefault(); say('pok', ''); say('perr', '');
  const f = $('e-logo').files[0]; if (!f) { say('perr', 'Choose an image first.'); return; }
  if (!/^image\/(png|jpeg|webp)$/.test(f.type) || f.size > 300 * 1024) { say('perr', 'Use a PNG, JPEG or WebP image under 300 KB.'); return; }
  if (DEMO) { say('perr', 'Logo uploads are switched off in the sample.'); return; }
  const data = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result)); r.onerror = no; r.readAsDataURL(f); });
  try { await api('admin/logo-upload', { id: prof.id, data }); await openProfile(prof.id); say('pok', 'Logo uploaded.'); } catch (er) { fail('perr')(er); } };

/* ---------- search ---------- */
$('f-search').onsubmit = async e => { e.preventDefault(); const q = $('q').value.trim(); if (q.length < 2) { say('desk-err', 'Type at least 2 letters to search.'); return; }
  say('desk-err', ''); let res;
  try {
    if (DEMO) { const n = q.toLowerCase(), has = s => String(s || '').toLowerCase().includes(n);
      res = { customers: SAMPLE.customers.filter(c => [c.business, c.owner, c.city, c.plan, c.status, c.bio].some(has)),
        tickets: SAMPLE.tickets.map(sampleTicket).filter(t => { const c = custById(t.customer) || {}; return [t.id, t.subject, t.status, t.plan, t.business, c.owner, c.city, ...t.answers.flat(), ...t.thread.map(m => m.text)].some(has); }) }; }
    else res = await api('admin/search?q=' + encodeURIComponent(q), null, 'GET');
  } catch (er) { fail('desk-err')(er); return; }
  $$('[data-pane]').forEach(s => { s.hidden = s.dataset.pane !== 'search'; });
  $('sr-t').replaceChildren(...res.tickets.map(ticketRow)); if (!res.tickets.length) $('sr-t').append(el('p', 'empty', 'No tickets mention "' + q + '".'));
  $('sr-c').replaceChildren(...res.customers.map(custRow)); if (!res.customers.length) $('sr-c').append(el('p', 'empty', 'No customers match "' + q + '".'));
};
$('search-close').onclick = () => { $('q').value = ''; tab('tickets'); };

/* ---------- payments ---------- */
const KIND = { paid: 'Paid', pending: 'Processing', status: 'Status change', rejected: 'Refused webhook' };
async function loadPayments() {
  const tb = $('paytable').querySelector('tbody'); tb.replaceChildren();
  try { const list = DEMO ? SAMPLE.payments.map(p => ({ ...p, at: new Date(p.at).toISOString() })) : (await api('admin/payments')).payments;
    list.forEach(p => { const tr = el('tr', p.kind === 'rejected' ? 'bad' : '');
      tr.append(el('td', null, when(p.at)), el('td', null, KIND[p.kind] || p.kind), el('td', 'mono', p.ref), el('td', null, money(p.amount)),
        el('td', null, p.detail || [p.status && (STATUS[p.status] || p.status), p.reason && 'Reason: ' + p.reason, p.type].filter(Boolean).join(', '))); tb.append(tr); });
    if (!list.length) { const tr = el('tr'); const td = el('td', 'empty', 'No payments yet. They show up the moment Stripe confirms one.'); td.colSpan = 5; tr.append(td); tb.append(tr); } }
  catch (e) { fail('desk-err')(e); }
}

/* ---------- activity log ---------- */
const logQuery = () => ({ q: $('lq').value.trim(), type: $('lt').value, from: $('lf').value, to: $('lto').value });
function filterSample(q) { return SAMPLE.log.filter(e => (!q.type || e.type.startsWith(q.type)) && (!q.q || JSON.stringify(e).toLowerCase().includes(q.q.toLowerCase())) && (!q.from || e.at >= q.from) && (!q.to || e.at.slice(0, 10) <= q.to)).sort((a, b) => b.at.localeCompare(a.at)); }
async function loadLog() {
  const tb = $('logtable').querySelector('tbody'); tb.replaceChildren();
  try { const q = logQuery(), list = DEMO ? filterSample(q) : (await api('admin/log', q)).entries;
    list.forEach(e => { const tr = el('tr', e.result === 'fail' || e.result === 'rejected' ? 'bad' : '');
      const d = Object.entries(e.detail || {}).map(([k, v]) => k + ': ' + (Array.isArray(v) ? v.join(', ') : v)).join(' / ');
      tr.append(el('td', null, when(e.at)), el('td', 'mono', e.actor), el('td', null, e.type), el('td', null, e.result), el('td', null, d)); tb.append(tr); });
    if (!list.length) { const tr = el('tr'); const td = el('td', 'empty', 'Nothing matches. Try fewer words or a wider date range.'); td.colSpan = 5; tr.append(td); tb.append(tr); } }
  catch (e) { fail('desk-err')(e); }
}
$('f-log').onsubmit = e => { e.preventDefault(); loadLog(); };
$('lcsv').onclick = async () => {
  try { let blob;
    if (DEMO) { const cell = v => { let s = typeof v === 'string' ? v : JSON.stringify(v ?? ''); if (/^[=+\-@]/.test(s)) s = "'" + s; return '"' + s.replace(/"/g, '""') + '"'; };
      blob = new Blob([['at,actor,type,result,detail', ...filterSample(logQuery()).map(e => [e.at, e.actor, e.type, e.result, e.detail].map(cell).join(','))].join('\r\n')], { type: 'text/csv' }); }
    else blob = await api('admin/log.csv', logQuery());
    const a = el('a'); a.href = URL.createObjectURL(blob); a.download = 'gulfside-activity-' + new Date().toISOString().slice(0, 10) + (DEMO ? '-sample' : '') + '.csv'; document.body.append(a); a.click(); a.remove();
  } catch (e) { fail('desk-err')(e); } };

/* ---------- sign-in, email code, forgot, set password, authenticator ---------- */
function openDesk() { show('v-desk'); $('who').textContent = DEMO ? 'Sample owner' : 'Studio owner'; filter = 'open'; tab('tickets'); }
$$('[data-go]').forEach(b => { b.onclick = () => { show(b.dataset.go); }; });
$('f-signin').onsubmit = async e => { e.preventDefault(); $('si-err').className = 'err'; say('si-err', '');
  if (DEMO) { openDesk(); return; }
  const email = $('si-email').value.trim(), password = $('si-pw').value, code = $('si-code').value.replace(/\D/g, '');
  if (!email || !password) { say('si-err', 'Enter your email and password.'); return; }
  if (code.length !== 6) { say('si-err', 'Enter the 6-digit code from your authenticator app.'); return; }
  try { const r = await api('admin/login', { email, password, code }); $('si-pw').value = ''; $('si-code').value = '';
    if (r.verify) { loginTicket = r.ticket; show('v-mailcode'); } else openDesk(); } catch (er) { fail('si-err')(er); } };
$('f-mailcode').onsubmit = async e => { e.preventDefault(); say('mc-err', ''); const code = $('mc-code').value.replace(/\D/g, '');
  if (code.length !== 6) { say('mc-err', 'Enter the 6-digit code from the email.'); return; }
  try { await api('admin/login-verify', { ticket: loginTicket, code }); loginTicket = ''; $('mc-code').value = ''; openDesk(); } catch (er) { fail('mc-err')(er); } };
$('f-forgot').onsubmit = async e => { e.preventDefault(); const email = $('fg-email').value.trim(); if (!email) return;
  try { const r = DEMO ? { message: "If that's the admin email, a link is on its way. (Sample: nothing was sent.)" } : await api('admin/forgot', { email }); say('fg-ok', r.message); }
  catch (er) { say('fg-ok', ''); say('fg-ok', er.message); } };
function drawEnroll(secret, uri) {
  $('secret').textContent = secret.match(/.{1,4}/g).join(' '); $('otpuri').textContent = uri;
  const cv = $('qr'), ctx = cv.getContext('2d');
  try { const m = window.GSQR.encode(uri), n = m.length, q = 4, sc = Math.floor(cv.width / (n + 2 * q)), off = Math.floor((cv.width - sc * n) / 2);
    ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, cv.width, cv.height); ctx.fillStyle = '#111316';
    m.forEach((row, y) => row.forEach((d, x) => { if (d) ctx.fillRect(off + x * sc, off + y * sc, sc, sc); })); }
  catch { cv.hidden = true; }
  $('copy-secret').onclick = async () => { try { await navigator.clipboard.writeText(secret); $('copy-secret').textContent = 'Copied'; } catch { $('copy-secret').textContent = 'Select the key and copy it'; } };
  show('v-enroll');
}
$('f-set').onsubmit = async e => { e.preventDefault(); say('sp-err', ''); const pw = $('sp-pw').value;
  if (pw.length < 12) { say('sp-err', 'Use at least 12 characters. A short sentence works well.'); return; }
  if (pw !== $('sp-pw2').value) { say('sp-err', "The two passwords don't match. Type them again."); return; }
  try { const r = DEMO ? { secret: 'JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP', uri: 'otpauth://totp/Vanside Sites%20Studio:admin?secret=JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP&issuer=Vanside Sites%20Studio&algorithm=SHA1&digits=6&period=30' } : await api('admin/set-password', { token: setToken, password: pw });
    newPw = pw; $('sp-pw').value = $('sp-pw2').value = ''; setToken = ''; drawEnroll(r.secret, r.uri); } catch (er) { fail('sp-err')(er); } };
$('f-enroll').onsubmit = async e => { e.preventDefault(); say('en-err', ''); const code = $('en-code').value.replace(/\D/g, '');
  if (code.length !== 6) { say('en-err', 'Enter the 6-digit code your app shows now.'); return; }
  try { if (!DEMO) await api('admin/totp-confirm', { email: $('en-email').value.trim(), password: newPw, code }); newPw = '';
    show('v-signin'); say('si-err', ''); const n = $('si-err'); n.className = 'ok'; n.textContent = 'All set. Sign in with your password and a fresh code.'; n.hidden = false; }
  catch (er) { fail('en-err')(er); } };
$('out').onclick = async () => { if (!DEMO) await api('admin/logout').catch(() => {}); show('v-signin'); };

/* ---------- start: real server or labeled sample ---------- */
(async () => {
  const h = location.hash; const m = /^#set=([a-f0-9]{64})$/.exec(h);
  if (m) { setToken = m[1]; history.replaceState(null, '', location.pathname); } // keep the token out of history and screenshots
  let status = 0;
  if (location.protocol !== 'file:') { try { status = (await fetch('/api/admin/me', { method: 'POST', credentials: 'same-origin', headers: { 'content-type': 'application/json' }, body: '{}' })).status; } catch { status = 0; } }
  DEMO = ![200, 401, 503].includes(status);
  if (DEMO) { $('demo-note').hidden = false; $('f-signin').querySelectorAll('input').forEach(i => { i.required = false; }); $('f-signin').querySelector('button').textContent = 'Open the sample desk'; }
  if (setToken || (DEMO && h.startsWith('#set'))) show('v-set');
  else if (h === '#forgot') show('v-forgot');
  else if (status === 200) openDesk();
  else { show('v-signin'); if (status === 503) say('si-err', 'Admin sign-in is not set up on the server yet (ADMIN_EMAIL is missing).'); }
})();
