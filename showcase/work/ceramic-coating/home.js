/* Home page motion (GSAP + Lenis, bundled in vendor/) and the "Prep the panel" game. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  gsap.registerPlugin(ScrollTrigger);
  if (!reduce) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* split headline into words */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .06, delay: .15 });
  });

  ScrollTrigger.batch('[data-reveal]', { start: 'top 90%', once: true,
    onEnter: els => gsap.to(els, { opacity: 1, y: 0, duration: reduce ? 0 : .9, ease: 'power3.out', stagger: .08 }) });

  /* hook: each line lights up as it reaches the middle of the screen */
  document.querySelectorAll('[data-lines] span').forEach(s => ScrollTrigger.create({ trigger: s, start: 'top 70%', onEnter: () => s.classList.add('lit'), onLeaveBack: () => s.classList.remove('lit') }));

  /* counters: real facts about the service, no invented numbers */
  document.querySelectorAll('[data-count]').forEach(el => {
    const o = { v: 0 }, pre = el.dataset.pre || '';
    el.textContent = pre + el.dataset.count;
    gsap.fromTo(o, { v: 0 }, { v: +el.dataset.count, duration: reduce ? 0 : 1.6, ease: 'power2.out',
      scrollTrigger: { trigger: el, start: 'top 90%', once: true }, onUpdate: () => el.textContent = pre + Math.round(o.v) });
  });

  /* pinned two steps (desktop); the photo follows the step */
  const pin = document.querySelector('.pin'), steps = gsap.utils.toArray('.pin .pstep'), photos = gsap.utils.toArray('.pin-photos img');
  const showPhoto = i => photos.forEach((p, k) => p.classList.toggle('on', k === i));
  const act = i => { steps.forEach((s, k) => s.classList.toggle('on', k === i)); showPhoto(i); };
  ScrollTrigger.matchMedia({
    '(min-width: 861px)': () => {
      if (reduce) return;
      act(0);
      ScrollTrigger.create({ trigger: pin, start: 'top top', end: '+=' + steps.length * 60 + '%', pin: true,
        onUpdate: s => act(Math.min(steps.length - 1, Math.floor(s.progress * steps.length))) });
      gsap.to('.hero>img', { yPercent: 12, ease: 'none', scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: true } });
      const track = document.querySelector('.h-track');
      gsap.to(track, { x: () => -(track.scrollWidth - innerWidth), ease: 'none',
        scrollTrigger: { trigger: '.h-wrap', pin: true, scrub: 1, invalidateOnRefresh: true, end: () => '+=' + (track.scrollWidth - innerWidth) } });
    },
    '(max-width: 860px)': () => { steps.forEach((s, i) => ScrollTrigger.create({ trigger: s, start: 'top 60%', onEnter: () => act(i), onEnterBack: () => act(i) })); }
  });

  if (matchMedia('(hover:hover)').matches && !reduce) document.querySelectorAll('.magnetic').forEach(b => {
    b.addEventListener('mousemove', e => { const r = b.getBoundingClientRect();
      gsap.to(b, { x: (e.clientX - r.left - r.width / 2) * .25, y: (e.clientY - r.top - r.height / 2) * .25, duration: .3 }); });
    b.addEventListener('mouseleave', () => gsap.to(b, { x: 0, y: 0, duration: .5, ease: 'power3.out' }));
  });

  /* ===== Prep the panel: decontaminate the water spots -> apply the coating -> water beads ===== */
  const section = document.getElementById('play'), root = document.getElementById('coat-game');
  if (!section || !root) return;
  const hint = section.querySelector('.fx-hint'), stepLis = section.querySelectorAll('.fx-steps li');
  const done = section.querySelector('.fx-done'), skipBtn = section.querySelector('.fx-skip');
  let game = null, skipped = false, finished = false;

  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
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
    const beads = Array.from({ length: 34 }, () => ({ x: 60 + Math.random() * 680, y: 50 + Math.random() * 480, r: 4 + Math.random() * 8,
      at: Math.random() * .8, vy: 0 }));
    let t = 0;
    (function anim() {
      t += 1 / 60; g.clearRect(0, 0, 800, 600);
      for (const b of beads) {
        if (t < b.at) continue;
        const age = t - b.at; if (age > 1) b.vy = Math.min(b.vy + .25, 14); if (age > 1) b.y += b.vy;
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
    { name: 'Decontaminate', icon: '💧', hint: 'Drag across the panel to lift the water spots. It takes several passes.', mode: 'erase', radius: 42, goal: .85, strength: .3, rinse: true,
      fill: spotsFill(a.spots) },
    { name: 'Apply the coating', icon: '✨', hint: 'Brush the coating on in long, even passes until the panel is covered.', mode: 'paint', radius: 46, goal: .7,
      paint: coatPainter(a.sheen) },
  ]; }

  function showResult() {
    skipped = true; root.dataset.stage = 2; root.dataset.progress = 100;
    if (skipBtn) skipBtn.hidden = true; if (done) done.hidden = false;
    stepLis.forEach(li => li.className = 'done'); if (hint) hint.textContent = 'Coated. The water beads and rolls off.';
    finished = true;
  }

  function startGame() {
    if (game || skipped) return;
    game = 'loading';
    assets.then(a => {
      if (skipped) return;
      game = ServiceGame({ root, label: 'Panel: drag across the water spots, then brush on the coating', W: 800, H: 600, reduce,
        drawBase: photoBase(a.panel), drawMask: imageMask(a.mask), stages: buildStages(a),
        doneText: 'Coated. The water beads and rolls off.',
        onDone: () => {
          const stageEl = root.querySelector('.sg-stage'); beadingPayoff(stageEl);
          finished = true; if (done) done.hidden = false; if (skipBtn) skipBtn.hidden = true;
          if (!reduce && done) gsap.from(done, { opacity: 0, y: 16, duration: .6, ease: 'power3.out' });
          stepLis.forEach(li => li.className = 'done');
        } });
      const st = root.querySelector('.sg-stage');
      const sync = () => { const i = +st.dataset.stage || 0; stepLis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : ''); };
      new MutationObserver(sync).observe(st, { attributes: true, attributeFilter: ['data-stage'] });
      ScrollTrigger.refresh();
    }).catch(e => { console.error(e); root.innerHTML = '<p class="loading">The panel could not load. Use "Skip to the result" below.</p>'; });
  }

  /* lazy start: the game loads when it comes into view */
  ScrollTrigger.create({ trigger: root, start: 'top 85%', once: true, onEnter: startGame });

  /* Skip works before the game loads and during play */
  skipBtn.addEventListener('click', () => { if (game && game !== 'loading' && game.skip) game.skip(); else showResult(); });

  /* after "Play again" the engine restarts; clear the payoff and hide the result */
  root.addEventListener('click', e => {
    if (!finished || !e.target.closest('.sg-do')) return;
    finished = false; if (done) done.hidden = true; if (skipBtn) skipBtn.hidden = false;
    root.querySelectorAll('.bead-fx').forEach(x => x.remove());
    stepLis.forEach((li, k) => li.className = k === 0 ? 'now' : '');
  }, true); // capture: read the finished state from before this click (reduced motion finishes inside the click)
  addEventListener('load', () => ScrollTrigger.refresh());
})();
