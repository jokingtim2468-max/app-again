#!/usr/bin/env node
/* Site auditor: catches layout problems a screenshot skim misses, above all the top bar.
   Usage: node tools/audit-site.js <site-folder> [out-folder]
   Serves the folder, opens every *.html at desktop, laptop, tablet and phone widths, and exits 1 if anything FAILs.
   Checks:
     1. Top bar bleed: content behind a fixed/sticky header must not show through it. Measured by pixels:
        the header area is screenshotted, then the page under it is hidden and screenshotted again; any real
        difference means the page bleeds through. Done at many scroll positions over light and dark sections.
     2. Top bar collisions: other fixed elements (progress bars, banners) must not sit on or beside it with a gap.
     3. Top bar fit: links, phone and button must fit on one row at every width; nothing clipped or wrapped.
     4. Anchor jumps: every #link target lands below the header, not under it.
     5. General: console errors, broken images, sideways page scroll, text under 13px, phone tap targets under 40px.
   Then it writes header crops at every scroll stop to <out>/header-*.png and a contact sheet for a by-eye check. */
const { chromium } = require('playwright');
const http = require('http'), fs = require('fs'), path = require('path');

const root = path.resolve(process.argv[2] || '.'), out = path.resolve(process.argv[3] || path.join(root, '..', 'audit'));
fs.mkdirSync(out, { recursive: true });
const types = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.json': 'application/json' };
const server = http.createServer((q, r) => { const f = path.join(root, decodeURIComponent(q.url.split('?')[0]).replace(/\/$/, '/index.html'));
  if (!f.startsWith(root) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': types[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); });
const pages = fs.readdirSync(root).filter(f => f.endsWith('.html'));
const sizes = [['desktop', 1440, 900], ['laptop', 1280, 800], ['small-laptop', 1100, 800], ['tablet', 900, 1000], ['phone', 390, 844]];
const results = []; const add = (lvl, page, size, msg) => results.push({ lvl, page, size, msg });

/* find the top bar: the widest fixed/sticky element touching the top of the screen */
const findHeader = () => { const els = [...document.querySelectorAll('body *')].filter(e => { const c = getComputedStyle(e);
    if (!['fixed', 'sticky'].includes(c.position) || c.display === 'none' || c.visibility === 'hidden') return false;
    const r = e.getBoundingClientRect(); return r.top < 40 && r.height > 30 && r.height < 200 && r.width > innerWidth * .5; });
  els.sort((a, b) => b.getBoundingClientRect().width - a.getBoundingClientRect().width); return els[0] || null; };

(async () => {
  await new Promise(r => server.listen(0, r)); const base = `http://localhost:${server.address().port}/`;
  const browser = await chromium.launch(); const crops = [];
  for (const file of pages) for (const [size, w, h] of sizes) {
    const p = await browser.newPage({ viewport: { width: w, height: h }, hasTouch: size === 'phone' });
    const errs = []; p.on('pageerror', e => errs.push(e.message)); p.on('console', m => m.type() === 'error' && errs.push(m.text()));
    p.on('requestfailed', r => errs.push('failed to load ' + r.url().replace(base, '')));
    await p.goto(base + file, { waitUntil: 'load' }); await p.waitForTimeout(1200);
    errs.forEach(e => add('FAIL', file, size, 'console: ' + e));

    const gen = await p.evaluate(() => { const o = [];
      if (document.documentElement.scrollWidth > innerWidth + 1) o.push(['FAIL', `page scrolls sideways (${document.documentElement.scrollWidth}px wide on a ${innerWidth}px screen)`]);
      [...document.images].forEach(i => { if (i.complete && !i.naturalWidth) o.push(['FAIL', 'broken image ' + i.getAttribute('src')]); });
      const small = new Set(); document.querySelectorAll('body *').forEach(e => { if (![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return;
        const c = getComputedStyle(e); if (c.display !== 'none' && parseFloat(c.fontSize) < 13 && e.getClientRects().length) small.add(e.tagName.toLowerCase() + (e.className ? '.' + String(e.className).split(' ')[0] : '')); });
      if (small.size) o.push(['WARN', 'text under 13px: ' + [...small].slice(0, 6).join(', ')]);
      if (innerWidth < 500) { const tiny = []; document.querySelectorAll('a,button,input,select,[role=button]').forEach(e => { const r = e.getBoundingClientRect();
        if (r.width && r.height && (r.height < 40 || r.width < 40) && getComputedStyle(e).visibility !== 'hidden') tiny.push((e.textContent || e.getAttribute('aria-label') || e.tagName).trim().slice(0, 24)); });
        if (tiny.length) o.push(['WARN', `${tiny.length} tap targets under 40px: ` + tiny.slice(0, 5).join(' | ')]); }
      return o; });
    gen.forEach(([l, m]) => add(l, file, size, m));

    const hasHeader = await p.evaluate(`(${findHeader})() !== null`);
    if (!hasHeader) { add('WARN', file, size, 'no fixed or sticky top bar found'); await p.close(); continue; }
    await p.evaluate(`window.__hdr = (${findHeader})()`);

    /* 3. fit */
    const fit = await p.evaluate(() => { const hd = window.__hdr, hr = hd.getBoundingClientRect(), o = [];
      const kids = [...hd.querySelectorAll('a,button,span,b,div')].filter(e => { const c = getComputedStyle(e); const r = e.getBoundingClientRect();
        return c.display !== 'none' && c.visibility !== 'hidden' && r.width > 0 && e.textContent.trim() && !e.querySelector('a,button') && r.top < hr.bottom; });
      const mids = kids.map(e => { const r = e.getBoundingClientRect(); return (r.top + r.bottom) / 2; });
      if (mids.length && Math.max(...mids) - Math.min(...mids) > 12) o.push('top bar items are on more than one row');
      kids.forEach(e => { const r = e.getBoundingClientRect(); if (r.right > hr.right + 1 || r.left < hr.left - 1) o.push('cut off at the edge: ' + e.textContent.trim().slice(0, 30));
        if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflow !== 'visible') o.push('text clipped: ' + e.textContent.trim().slice(0, 30));
        const tops = new Set(); const tw = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); let tn;  // text glyphs only: icon boxes like .logo i used to read as a second line
        while ((tn = tw.nextNode())) { if (!tn.textContent.trim()) continue; const rg = document.createRange(); rg.selectNodeContents(tn); [...rg.getClientRects()].filter(q => q.width > 1).forEach(q => tops.add(Math.round(q.top / 4))); }
        if (tops.size > 1) o.push('text wraps onto two lines: ' + e.textContent.trim().slice(0, 30)); });
      return [...new Set(o)]; });
    fit.forEach(m => add('FAIL', file, size, m));

    /* 2. collisions with other fixed things near the top */
    const coll = await p.evaluate(() => { const hd = window.__hdr, hr = hd.getBoundingClientRect(), o = [];
      document.querySelectorAll('body *').forEach(e => { if (e === hd || hd.contains(e) || e.contains(hd)) return; const c = getComputedStyle(e);
        if (!['fixed', 'sticky'].includes(c.position) || c.display === 'none' || +c.opacity === 0) return; const r = e.getBoundingClientRect();
        if (!r.width || !r.height || r.top > hr.bottom + 24) return;
        o.push(`"${e.className || e.tagName}" is fixed at the top too (y ${Math.round(r.top)}-${Math.round(r.bottom)}) and ${r.bottom > hr.top && r.top < hr.bottom ? 'overlaps' : 'floats beside'} the top bar; build it into the bar instead`); });
      return o; });
    coll.forEach(m => add('FAIL', file, size, m));

    /* 1. bleed: compare the header area with the page under it hidden vs shown */
    const H = await p.evaluate(() => document.documentElement.scrollHeight), stops = 10; let worst = 0, worstAt = 0;
    for (let i = 0; i < stops; i++) {
      const y = Math.round((H - h) * i / (stops - 1));
      await p.evaluate(y => { window.scrollTo(0, y); window.__hdr.classList.remove('away'); window.__hdr.style.transform = 'none'; }, y); await p.waitForTimeout(350);
      const box = await p.evaluate(() => { const r = window.__hdr.getBoundingClientRect(); return { x: Math.max(0, r.left), y: Math.max(0, r.top), width: Math.min(innerWidth, r.right) - Math.max(0, r.left), height: r.height }; });
      if (box.height < 4 || box.y > 40) continue;
      const shown = await p.screenshot({ clip: box });
      await p.evaluate(() => { const st = document.createElement('style'); st.id = '__hide'; const hd = window.__hdr;
        hd.setAttribute('data-keep', ''); hd.querySelectorAll('*').forEach(e => e.setAttribute('data-keep', ''));
        let a = hd.parentElement; while (a) { a.setAttribute('data-keep', ''); a = a.parentElement; }
        st.textContent = 'body *:not([data-keep]){visibility:hidden!important} html,body{background:#808080!important}'; document.head.append(st); });
      await p.waitForTimeout(80);
      const hidden = await p.screenshot({ clip: box });
      await p.evaluate(() => { document.getElementById('__hide').remove(); document.querySelectorAll('[data-keep]').forEach(e => e.removeAttribute('data-keep')); });
      const d = await p.evaluate(async ([a, b]) => { const load = s => new Promise(r => { const i = new Image(); i.onload = () => r(i); i.src = 'data:image/png;base64,' + s; });
        const [A, B] = await Promise.all([load(a), load(b)]); const c = document.createElement('canvas'); c.width = A.width; c.height = A.height; const g = c.getContext('2d');
        g.drawImage(A, 0, 0); const da = g.getImageData(0, 0, c.width, c.height).data; g.drawImage(B, 0, 0); const db = g.getImageData(0, 0, c.width, c.height).data;
        let n = 0, tot = 0; for (let k = 0; k < da.length; k += 16) { tot++; if (Math.abs(da[k] - db[k]) + Math.abs(da[k + 1] - db[k + 1]) + Math.abs(da[k + 2] - db[k + 2]) > 24) n++; } return n / tot; },
        [shown.toString('base64'), hidden.toString('base64')]);
      if (d > worst) { worst = d; worstAt = y; }
      const f = path.join(out, `header-${file.replace('.html', '')}-${size}-${i}.png`); fs.writeFileSync(f, shown); crops.push(f);
    }
    if (worst > .03) add('FAIL', file, size, `page shows through the top bar (${Math.round(worst * 100)}% of its pixels change with the content behind it, worst at scroll ${worstAt}px). Make the bar solid enough (about 94%+ opaque)`);
    else if (worst > .005) add('WARN', file, size, `faint bleed through the top bar (${(worst * 100).toFixed(1)}%)`);

    /* 4. anchors */
    const anchors = await p.evaluate(() => [...new Set([...document.querySelectorAll('a[href^="#"]')].map(a => a.getAttribute('href')).filter(h => h.length > 1))]);
    for (const a of anchors) {
      const r = await p.evaluate(a => { const t = document.querySelector(a); if (!t) return 'missing'; t.scrollIntoView({ block: 'start' });
        return new Promise(res => setTimeout(() => { const hd = window.__hdr, hb = hd.getBoundingClientRect().bottom, top = t.getBoundingClientRect().top; res(top < hb - 2 ? Math.round(hb - top) : 0); }, 250)); }, a);
      if (r === 'missing') add('FAIL', file, size, `link ${a} points at nothing`); else if (r) add('FAIL', file, size, `link ${a} lands ${r}px under the top bar (raise scroll-padding-top)`);
    }
    await p.close();
  }

  /* contact sheet of every header crop, for the by-eye check */
  if (crops.length) { const p = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await p.setContent('<body style="margin:0;background:#fff">' + crops.map(f => `<div style="font:12px monospace;margin:6px 0 2px">${path.basename(f)}</div><img style="max-width:1440px;display:block;border:1px solid #ccc" src="data:image/png;base64,${fs.readFileSync(f).toString('base64')}">`).join('') + '</body>');
    await p.screenshot({ path: path.join(out, 'header-sheet.png'), fullPage: true }); await p.close(); }
  await browser.close(); server.close();

  const fails = results.filter(r => r.lvl === 'FAIL');
  const grouped = {}; results.forEach(r => { const k = `${r.lvl}  ${r.msg}`; (grouped[k] = grouped[k] || []).push(`${r.page}@${r.size}`); });
  const lines = Object.entries(grouped).sort().map(([k, v]) => `${k}\n      on: ${v.join(', ')}`);
  const report = `Audit of ${root}\n${fails.length} fail, ${results.length - fails.length} warn\n\n${lines.join('\n') || 'All checks passed.'}\n\nLook at ${path.join(out, 'header-sheet.png')} by eye as well.\n`;
  fs.writeFileSync(path.join(out, 'report.txt'), report); console.log(report);
  process.exit(fails.length ? 1 : 0);
})().catch(e => { console.error(e); server.close(); process.exit(2); });
