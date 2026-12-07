/* ===== Per-client config: the only block to edit for a new business ===== */
const BIZ = {
  name: "Gulf Glaze Coatings",
  city: "Miami",
  area: "Miami, Coral Gables, Doral and the Keys",
  phone: "(555) 555-0131",
  hours: "Mon to Sat, 8 am to 6 pm. [weekend hours]",
  demoNote: "Example site for a fictional business. Photos: Pexels (see ../../shared/CREDITS.md). Coating brand, durability and warranty terms are [placeholders]."
};

(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const tel = BIZ.phone.replace(/\D/g, "");
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));

  /* fill the business details from BIZ */
  document.querySelectorAll('[data-biz]').forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll('[data-biz-tel]').forEach(e => e.textContent = BIZ.phone);
  document.querySelectorAll('[data-tel]').forEach(e => e.href = 'tel:+1' + tel);
  document.querySelectorAll('[data-call]').forEach(e => e.textContent = 'Call ' + BIZ.phone);
  document.title = document.title.replace('{biz}', BIZ.name);

  /* top bar: solid, with a thin progress line and a menu on phones */
  const top = document.getElementById('top'), menu = top.querySelector('.menu'), prog = top.querySelector('.prog');
  menu.addEventListener('click', () => { const o = top.classList.toggle('open'); menu.setAttribute('aria-expanded', o); menu.textContent = o ? 'Close' : 'Menu'; });
  const onScroll = () => {
    const max = document.documentElement.scrollHeight - innerHeight;
    prog.style.transform = `scaleX(${max > 0 ? clamp(scrollY / max) : 0})`;
  };
  addEventListener('scroll', onScroll, { passive: true }); onScroll();

  /* smooth scroll (Lenis) and GSAP only when motion is allowed */
  if (window.gsap && window.ScrollTrigger) gsap.registerPlugin(ScrollTrigger);
  if (!reduce && window.Lenis && window.gsap) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* headline: words rise in once */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce && window.gsap) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .05, delay: .1 });
  });

  /* reveal on enter (CSS sets the start state only when JS runs) */
  const io = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    e.target.classList.add('in'); e.target.classList.add('on'); io.unobserve(e.target);
  }), { rootMargin: '0px 0px -8% 0px' });
  document.querySelectorAll('[data-rv], [data-bar]').forEach(el => io.observe(el));

  /* gloss meter: illustrative counter, final value shown without motion */
  const gl = document.querySelector('[data-gloss]');
  if (gl) {
    const target = +gl.dataset.gloss, o = { v: reduce ? target : 0 };
    const paint = () => { gl.firstChild.nodeValue = Math.round(o.v); };
    paint();
    if (!reduce && window.gsap) {
      const started = () => { gsap.to(o, { v: target, duration: 1.6, ease: 'power2.out', onUpdate: paint }); };
      started();
    }
  }

  /* hero: the water beads roll off as the panel scrolls away (scroll driven, no pinning) */
  const win = document.getElementById('window'), pile = document.getElementById('pile');
  const moveWorld = () => {
    if (win) { const r = win.getBoundingClientRect(); const p = clamp(-(r.top - 48) / Math.max(1, r.height * .85)); win.style.setProperty('--p', (p * p).toFixed(3)); }
    if (pile) { const r = pile.getBoundingClientRect(); pile.style.setProperty('--e', clamp((innerHeight * .95 - r.top) / (innerHeight * .6)).toFixed(3)); }
  };
  if (!reduce) { let tick = false; addEventListener('scroll', () => { if (!tick) { tick = true; requestAnimationFrame(() => { tick = false; moveWorld(); }); } }, { passive: true }); }
  if (pile && reduce) pile.style.setProperty('--e', 1);
  if (!reduce) moveWorld(); else { /* beads stay where they sit; layers stay exploded */ }

  /* booking form: validated on the page; the demo never sends anything */
  const form = document.getElementById('bookform');
  if (form) {
    form.addEventListener('submit', e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector('.err');
      const miss = [['name', 'your name'], ['phone', 'a phone number'], ['car', 'your car']].filter(([k]) => !String(f.get(k) || '').trim()).map(([, v]) => v);
      if (miss.length) { err.textContent = 'Please add ' + miss.join(' and ') + ' so we can reach you.'; return; }
      if (String(f.get('phone')).replace(/\D/g, '').length < 10) { err.textContent = 'That phone number looks short. Use 10 digits, area code first.'; return; }
      err.textContent = '';
      const ok = document.querySelector('.ok');
      ok.querySelector('[data-o=name]').textContent = f.get('name').trim().split(' ')[0];
      ok.querySelector('[data-o=what]').textContent = f.get('service');
      ok.classList.add('on'); form.hidden = true; ok.scrollIntoView({ block: 'center', behavior: reduce ? 'auto' : 'smooth' }); ok.focus?.();
    });
  }

  /* ===== The prep test: decontaminate the water spots -> apply the coating -> water beads roll off ===== */
  const root = document.getElementById('panel-test');
  if (!root) return;
  const section = document.getElementById('test');
  const resultEl = section.querySelector('.result'), skipBtn = section.querySelector('.skip-btn');
  const stepsEl = () => root.querySelector('.sg-steps');
  let game = null, skipped = false, finished = false;

  const load = src => { const i = new Image(); i.src = src; i.draggable = false; return i.decode().then(() => i); };
  const assets = Promise.all(['img/panel.jpg', 'img/panel-mask.png', 'img/water-spots.png', 'img/coat-sheen.png'].map(load))
    .then(([panel, mask, spots, sheen]) => ({ panel, mask, spots, sheen }));

  /* the coating is painted in as a sheen: brushed areas take on the photo's own gloss, lit by the panel's light */
  function coatPainter(sheenImg) {
    const rv = document.createElement('canvas'), rc = rv.getContext('2d'); let sheet = null;
    const paint = (c, x, y, r, all, m) => {
      const W = c.canvas.width, H = c.canvas.height;
      if (rv.width !== W) { rv.width = W; rv.height = H; }
      if (all) { rc.fillStyle = '#000'; rc.fillRect(0, 0, W, H); }
      else { const R = r * 1.4, g = rc.createRadialGradient(x, y, 0, x, y, R);
        g.addColorStop(0, 'rgba(0,0,0,.9)'); g.addColorStop(.6, 'rgba(0,0,0,.6)'); g.addColorStop(1, 'rgba(0,0,0,0)');
        rc.globalCompositeOperation = 'lighter'; rc.globalAlpha = .7; rc.fillStyle = g; rc.fillRect(x - R, y - R, R * 2, R * 2); }
      rc.globalAlpha = 1; rc.globalCompositeOperation = 'source-over';
      c.save(); c.globalCompositeOperation = 'source-over'; c.clearRect(0, 0, W, H);
      if (!sheet) sheet = settle(randomSheet(sheenImg, W, H, maskBox(m)), m);
      c.drawImage(sheet, 0, 0);
      c.globalCompositeOperation = 'destination-in'; c.drawImage(rv, 0, 0); c.drawImage(m, 0, 0); c.restore();
    };
    paint.reset = () => { rc.clearRect(0, 0, rv.width, rv.height); sheet = null; };
    return paint;
  }

  /* water spots: real photo of dried rings and residue, randomised each play */
  function spotsFill(spotsImg) {
    return (c, W, H, m) => {
      c.drawImage(settle(randomSheet(spotsImg, W, H, maskBox(m)), m), 0, 0);
      c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over';
    };
  }

  /* water beads on the coated panel: beads sit where they land, then roll down and off */
  function beadingPayoff(stageEl) {
    if (reduce) return;
    const cv = document.createElement('canvas'); cv.width = 800; cv.height = 600; cv.className = 'bead-fx'; cv.setAttribute('aria-hidden', 'true');
    stageEl.appendChild(cv);
    const g = cv.getContext('2d');
    const beads = Array.from({ length: 34 }, () => ({ x: 60 + Math.random() * 680, y: 50 + Math.random() * 480, r: 4 + Math.random() * 8, at: Math.random() * .8, vy: 0 }));
    let t = 0;
    (function anim() {
      t += 1 / 60; g.clearRect(0, 0, 800, 600);
      for (const b of beads) {
        if (t < b.at) continue;
        const age = t - b.at; if (age > 1) { b.vy = Math.min(b.vy + .25, 14); b.y += b.vy; }
        const k = Math.min(1, age * 4), fade = Math.max(0, Math.min(1, (3.2 - t) * 2)), y = b.y, x = b.x, r = b.r * k;
        g.globalAlpha = fade;
        g.fillStyle = 'rgba(0,0,0,.2)'; g.beginPath(); g.ellipse(x, y + .8, r * .8, r * 1.4, 0, 0, Math.PI * 2); g.fill();
        g.fillStyle = 'rgba(255,255,255,.22)'; g.beginPath(); g.ellipse(x, y, r * .62, r * 1.3, 0, 0, Math.PI * 2); g.fill();
        g.fillStyle = 'rgba(255,255,255,.9)'; g.beginPath(); g.arc(x - r * .28, y - r * .55, Math.max(.7, r * .26), 0, Math.PI * 2); g.fill();
      }
      g.globalAlpha = 1;
      if (t < 3.4) requestAnimationFrame(anim); else cv.remove();
    })();
  }

  function buildStages(a) { return [
    { name: 'Decontaminate', icon: '', hint: 'Drag across the panel to lift the water spots. It takes several passes.', mode: 'erase', radius: 42, goal: .85, strength: .3, rinse: true,
      fill: spotsFill(a.spots) },
    { name: 'Apply the coating', icon: '', hint: 'Brush the coating on in long, even passes until the panel is covered.', mode: 'paint', radius: 46, goal: .7,
      paint: coatPainter(a.sheen) },
  ]; }

  const setSteps = i => { const lis = section.querySelectorAll('.sg-steps li'); lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : ''); };
  function showResult() {
    skipped = true; finished = true; root.dataset.stage = 2; root.dataset.progress = 100;
    root.innerHTML = ''; if (skipBtn) skipBtn.hidden = true; resultEl.classList.add('on');
  }

  function startGame() {
    if (game || skipped) return;
    game = 'loading';
    assets.then(a => {
      if (skipped) return;
      root.innerHTML = '';
      game = ServiceGame({ root, label: 'Test panel: drag across the water spots, then brush on the coating', W: 800, H: 600, reduce,
        drawBase: photoBase(a.panel), drawMask: imageMask(a.mask), stages: buildStages(a),
        doneText: 'Coated. The water beads and rolls off.',
        onDone: () => {
          const stageEl = root.querySelector('.sg-stage'); beadingPayoff(stageEl);
          finished = true; resultEl.classList.add('on'); if (skipBtn) skipBtn.hidden = true;
          if (!reduce && window.gsap) gsap.from(resultEl, { opacity: 0, y: 14, duration: .6, ease: 'power3.out' });
          setSteps(2);
        } });
      const st = root.querySelector('.sg-stage');
      st.tabIndex = 0; st.setAttribute('role', 'group');
      const sync = () => setSteps(+st.dataset.stage || 0);
      new MutationObserver(sync).observe(st, { attributes: true, attributeFilter: ['data-stage'] });
      if (window.ScrollTrigger) ScrollTrigger.refresh();
    }).catch(e => { console.error(e); root.innerHTML = '<p class="loading">The test panel could not load. Use "Skip to the result" below.</p>'; });
  }

  /* lazy start: the game loads when it comes into view */
  const lazy = new IntersectionObserver(es => { if (es[0].isIntersecting) { lazy.disconnect(); startGame(); } }, { rootMargin: '0px 0px -15% 0px' });
  lazy.observe(root);

  /* Skip works before the game loads and during play */
  skipBtn.addEventListener('click', () => { if (game && game !== 'loading' && game.skip) game.skip(); else showResult(); });

  /* Play again: the engine restarts; hide the payoff and the result */
  root.addEventListener('click', e => {
    if (!finished || !e.target.closest('.sg-do')) return;
    finished = false; resultEl.classList.remove('on'); if (skipBtn) skipBtn.hidden = false;
    root.querySelectorAll('.bead-fx').forEach(x => x.remove());
    setSteps(0);
  }, true); // capture: read the finished state from before this click
  addEventListener('load', () => { if (window.ScrollTrigger) ScrollTrigger.refresh(); });
})();
