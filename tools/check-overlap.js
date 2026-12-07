#!/usr/bin/env node
// Finds text that is covered by, or jammed against, other things on a page.
// Usage: node tools/check-overlap.js <site-folder> [out-folder]
// Mark intentional overlaps (fanned cards, collages) with data-overlap-ok.
// Checks every .html page at 1280x800 and 390x844, scrolling through the page.
// Reports: (1) text whose visible point is covered by another element,
//          (2) boxes with a border or background whose top edge touches the section above with no gap.
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path");
const dir = path.resolve(process.argv[2] || "."); const out = process.argv[3];
const pages = fs.readdirSync(dir).filter(f => f.endsWith(".html"));
(async () => {
  const b = await chromium.launch(); let fails = 0;
  for (const [w, h] of [[1280, 800], [390, 844]]) for (const f of pages) {
    const p = await b.newPage({ viewport: { width: w, height: h }, reducedMotion: "reduce" });
    await p.goto("file://" + path.join(dir, f)); await p.waitForTimeout(800);
    const total = await p.evaluate(() => document.documentElement.scrollHeight);
    const seen = new Set();
    for (let y = 0; y < total; y += Math.floor(h * 0.8)) {
      await p.evaluate(y => scrollTo(0, y), y); await p.waitForTimeout(250);
      const found = await p.evaluate(() => {
        const res = []; const vis = e => { const s = getComputedStyle(e); return s.visibility !== "hidden" && s.display !== "none" && +s.opacity > 0.05; };
        const fixed = e => { for (let a = e; a && a !== document.body; a = a.parentElement) { const s = getComputedStyle(a).position; if (s === "fixed" || s === "sticky") return true; } return false; };
        for (const e of document.querySelectorAll("h1,h2,h3,h4,p,li,b,strong,span,a,button,label,td,th,figcaption")) {
          if (!vis(e) || fixed(e) || e.closest('details:not([open]) > :not(summary)') || e.closest('[data-overlap-ok]') || [...document.querySelectorAll('*')].some(f => f.contains(e) && getComputedStyle(f).backfaceVisibility === 'hidden')) continue;
          const t = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join(" ");
          if (t.length < 2) continue;
          const r = e.getBoundingClientRect(); if (r.width < 4 || r.height < 4 || r.bottom < 70 || r.top > innerHeight - 70) continue;
          const pts = [[r.left + 3, r.top + r.height / 2], [r.left + r.width / 2, r.top + r.height / 2], [r.right - 3, r.top + r.height / 2]];
          for (const [x, y] of pts) {
            if (x < 0 || x > innerWidth) continue;
            const top = document.elementFromPoint(x, y);
            const lbl = e.closest('label'); if (top && (top.tagName === 'INPUT' || top.tagName === 'SELECT') && (+getComputedStyle(top).opacity < 0.1 || (lbl && lbl.contains(top)))) continue;
            if (top && top !== e && !e.contains(top) && !top.contains(e) && !fixed(top)) { res.push({ kind: "covered", text: t.slice(0, 50), by: top.tagName.toLowerCase() + (top.className && typeof top.className === "string" ? "." + top.className.split(" ")[0] : "") }); break; }
          }
        }
        const eff = x => { for (let a = x; a; a = a.parentElement) { const c = getComputedStyle(a).backgroundColor; if (c !== "rgba(0, 0, 0, 0)" && c !== "transparent") return c; } return "rgb(255, 255, 255)"; };
        for (const e of document.querySelectorAll("section *")) {
          const s = getComputedStyle(e); if (!vis(e) || fixed(e) || e.closest("[data-overlap-ok]")) continue;
          if (!(parseFloat(s.borderTopWidth) > 0 || s.backgroundColor !== "rgba(0, 0, 0, 0)")) continue;
          const r = e.getBoundingClientRect(); if (r.width < 120 || r.top < 70 || r.top > innerHeight - 20) continue;
          const x = r.left + Math.min(40, r.width / 2);
          const above = document.elementFromPoint(x, r.top - 4); if (!above || e.contains(above) || fixed(above)) continue;
          const sec = e.closest("section"); if (sec.contains(above) && eff(above) === eff(sec)) continue;
          if (eff(above) !== eff(e.parentElement)) res.push({ kind: "jammed", text: (e.innerText || "").trim().slice(0, 50), by: "a differently coloured block directly above it (no gap)" });
        }
        // Same photo shown twice in one group of cards (a gallery, swatch row or deck reads as padding or a mix-up).
        for (const g of document.querySelectorAll("body *")) {
          const kids = [...g.children].filter(k => k.querySelector("img") && k.getBoundingClientRect().width > 40);
          if (kids.length < 3 || g.closest("[data-overlap-ok]")) continue;
          const seenSrc = {};
          for (const k of kids) for (const src of new Set([...k.querySelectorAll("img")].map(i => i.currentSrc || i.src))) {
            if (seenSrc[src]) { res.push({ kind: "duplicate photo", text: src.split("/").pop(), by: "the same image used twice in one group of cards" }); break; }
            seenSrc[src] = 1;
          }
        }
        return res;
      });
      for (const x of found) { const k = x.kind + x.text + x.by; if (seen.has(k)) continue; seen.add(k); fails++; console.log(`FAIL ${w}px ${f}: ${x.kind} "${x.text}" by ${x.by}`); }
    }
    if (out) { fs.mkdirSync(out, { recursive: true }); await p.screenshot({ path: path.join(out, `${w}-${f}.png`), fullPage: true }); }
    await p.close();
  }
  await b.close(); console.log(fails ? `${fails} overlap problems` : "PASS: no covered or jammed text"); process.exit(fails ? 1 : 0);
})();
