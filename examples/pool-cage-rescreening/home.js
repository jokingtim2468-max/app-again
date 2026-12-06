/* Home page motion (GSAP + Lenis, bundled in vendor/) and the "Re-screen the cage" game. */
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

  /* counters: only counts that the page itself states */
  document.querySelectorAll('[data-count]').forEach(el => {
    const o = { v: 0 }, pre = el.dataset.pre || '';
    el.textContent = pre + el.dataset.count;
    gsap.fromTo(o, { v: 0 }, { v: +el.dataset.count, duration: reduce ? 0 : 1.6, ease: 'power2.out',
      scrollTrigger: { trigger: el, start: 'top 90%', once: true }, onUpdate: () => el.textContent = pre + Math.round(o.v) });
  });

  const pin = document.querySelector('.pin'), steps = gsap.utils.toArray('.pin .pstep'), photos = gsap.utils.toArray('.pin-photos img');
  const showPhoto = i => photos.forEach((p, k) => p.classList.toggle('on', k === i));
  ScrollTrigger.matchMedia({
    '(min-width: 861px)': () => {
      if (reduce) return;
      pin.classList.add('pinned');
      const act = i => { steps.forEach((s, k) => s.classList.toggle('on', k === i)); showPhoto(i); }; act(0);
      ScrollTrigger.create({ trigger: pin, start: 'top top', end: '+=' + steps.length * 60 + '%', pin: true,
        onUpdate: s => act(Math.min(steps.length - 1, Math.floor(s.progress * steps.length))) });
      gsap.to('.hero.h2>img', { yPercent: 12, ease: 'none', scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: true } });
      const track = document.querySelector('.h-track');
      gsap.to(track, { x: () => -(track.scrollWidth - innerWidth), ease: 'none',
        scrollTrigger: { trigger: '.h-wrap', pin: true, scrub: 1, invalidateOnRefresh: true, end: () => '+=' + (track.scrollWidth - innerWidth) } });
      return () => pin.classList.remove('pinned');
    },
    '(max-width: 860px)': () => { steps.forEach((s, i) => ScrollTrigger.create({ trigger: s, start: 'top 60%', onEnter: () => showPhoto(i), onEnterBack: () => showPhoto(i) })); }
  });

  if (matchMedia('(hover:hover)').matches && !reduce) document.querySelectorAll('.magnetic').forEach(b => {
    b.addEventListener('mousemove', e => { const r = b.getBoundingClientRect();
      gsap.to(b, { x: (e.clientX - r.left - r.width / 2) * .25, y: (e.clientY - r.top - r.height / 2) * .25, duration: .3 }); });
    b.addEventListener('mouseleave', () => gsap.to(b, { x: 0, y: 0, duration: .5, ease: 'power3.out' }));
  });

  /* ===== Re-screen the cage: rip out the old screen -> stretch the new one -> spline the frame -> compare ===== */
  const cage = document.getElementById('cage');
  if (!cage) { addEventListener('load', () => ScrollTrigger.refresh()); return; }

  const W = 800, H = 600, GOAL_SPLINE = .9;
  // the five screen bays of the photo (canvas px), inset from the frame. Traced by hand and checked over the photo.
  const BAYS = [[0, 250, 110, 468], [124, 262, 337, 462], [355, 262, 536, 455], [556, 268, 697, 432], [716, 276, 800, 428]];
  const panes = cage.querySelectorAll('.fx-pane'), lis = document.querySelectorAll('.fx-steps li');
  const done = cage.querySelector('.fx-done'), skip = cage.querySelector('.fx-skip');
  const hostEl = document.getElementById('screen-game');
  const splineCanvas = document.getElementById('spline'), sctx = splineCanvas.getContext('2d');
  const sbar = cage.querySelector('.spline-ui .sg-bar span'), shint = document.getElementById('spline-hint');
  const cmpBox = document.getElementById('cmp'), cmpRange = document.getElementById('cmp-range');
  const paneFor = [0, 0, 1, 2];                       // stage -> pane (stages 0 and 1 are both inside the ServiceGame)
  let stage = 0, play = null, game = null, obs = null, assets = null, raf = 0;

  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const assetsReady = Promise.all(['img/pool-cage.jpg', 'img/screen-mask.png', 'img/screen-torn.png', 'img/screen-mesh.png'].map(load))
    .then(([base, mask, torn, mesh]) => { assets = { base, mask, torn, mesh }; });

  const rnd = (a, b) => a + Math.random() * (b - a);
  const shuffle = a => { for (let i = a.length - 1; i > 0; i--) { const j = Math.random() * (i + 1) | 0; [a[i], a[j]] = [a[j], a[i]]; } return a; };

  /* a random window of a real photo, shaped to the bay (no stretching), flipped at random */
  function windowFor(img, bay, frac, cx, cy) {
    const bw = bay[2] - bay[0], bh = bay[3] - bay[1];
    let sw = img.width * frac, sh = sw * bh / bw;
    if (sh > img.height) { sh = img.height; sw = sh * bw / bh; }
    return { bay, flip: Math.random() < .5, sw, sh,
      sx: Math.max(0, Math.min(img.width - sw, img.width * cx - sw / 2)),
      sy: Math.max(0, Math.min(img.height - sh, img.height * cy - sh / 2)) };
  }
  /* draw each bay's window into its own rectangle, then keep only what is inside the panel mask */
  function bayLayer(img, plan) {
    const o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
    plan.forEach(t => { const [x0, y0, x1, y1] = t.bay, bw = x1 - x0, bh = y1 - y0;
      g.save(); g.beginPath(); g.rect(x0, y0, bw, bh); g.clip();
      if (t.flip) { g.translate(x0 + bw, y0); g.scale(-1, 1); g.drawImage(img, t.sx, t.sy, t.sw, t.sh, 0, 0, bw, bh); }
      else g.drawImage(img, t.sx, t.sy, t.sw, t.sh, x0, y0, bw, bh);
      g.restore(); });
    g.globalCompositeOperation = 'destination-in'; g.drawImage(assets.mask, 0, 0); return o;
  }

  /* a new play: which bays are torn (two or three of five), where each tear sits and how big, the mesh fit, the groove order and start */
  function newPlay() {
    const order = shuffle([0, 1, 2, 3, 4]), torn = order.slice(0, 2 + (Math.random() * 2 | 0));
    const tornPlan = torn.map(i => windowFor(assets.torn, BAYS[i], rnd(.5, .8), rnd(.5, .7), rnd(.5, .65)));
    const meshPlan = BAYS.map(b => windowFor(assets.mesh, b, rnd(.8, 1), rnd(.3, .7), rnd(.3, .7)));
    // spline grooves: the top and bottom edge of every bay, drawn as points 4 px apart
    const groups = [];
    BAYS.forEach(([x0, y0, x1, y1]) => [y0 + 4, y1 - 4].forEach(y => {
      const pts = []; for (let x = x0 + 6; x <= x1 - 6; x += 4) pts.push([x, y]);
      groups.push(Math.random() < .5 ? pts.reverse() : pts); }));
    shuffle(groups); groups.push(...groups.splice(0, groups.length * Math.random() | 0));   // random start point
    const flat = groups.flat();
    return { tornSheet: bayLayer(assets.torn, tornPlan), meshSheet: bayLayer(assets.mesh, meshPlan),
      groups, flat, covered: new Uint8Array(flat.length), count: 0, ki: 0, drawing: false, splineDone: false };
  }

  /* erase stage: the old screen is the layer you rip out. Paint stage: the new mesh is sprayed on through a soft brush. */
  const sheetPainter = sheet => {
    const rv = document.createElement('canvas'), rc = rv.getContext('2d');
    const paint = (c, x, y, r, all) => {
      const w = c.canvas.width, h = c.canvas.height;
      if (rv.width !== w) { rv.width = w; rv.height = h; }
      if (all) { rc.fillStyle = '#000'; rc.fillRect(0, 0, w, h); }
      else { const R = r * 1.4, g = rc.createRadialGradient(x, y, 0, x, y, R);
        g.addColorStop(0, 'rgba(0,0,0,.9)'); g.addColorStop(.6, 'rgba(0,0,0,.6)'); g.addColorStop(1, 'rgba(0,0,0,0)');
        rc.globalCompositeOperation = 'lighter'; rc.globalAlpha = .7; rc.fillStyle = g; rc.fillRect(x - R, y - R, R * 2, R * 2); }
      rc.globalAlpha = 1; rc.globalCompositeOperation = 'source-over';
      c.save(); c.clearRect(0, 0, w, h); c.drawImage(sheet, 0, 0);
      c.globalCompositeOperation = 'destination-in'; c.drawImage(rv, 0, 0); c.restore();
    };
    paint.reset = () => { rc.clearRect(0, 0, rv.width, rv.height); };
    return paint;
  };

  /* ----- spline stage ----- */
  const RADIUS = 16;
  function cover(px, py) {   // marks every groove point near (px, py); returns how many were new
    let n = 0; const R2 = RADIUS * RADIUS, f = play.flat, cv = play.covered;
    for (let i = 0; i < f.length; i++) if (!cv[i]) { const dx = f[i][0] - px, dy = f[i][1] - py; if (dx * dx + dy * dy <= R2) { cv[i] = 1; n++; } }
    play.count += n; return n;
  }
  function drawSpline() {
    const c = sctx; c.clearRect(0, 0, W, H);
    c.drawImage(assets.base, 0, 0, W, H);
    c.drawImage(play.meshSheet, 0, 0);
    c.setLineDash([6, 6]); c.lineWidth = 1.5; c.strokeStyle = 'rgba(255,255,255,.75)';
    play.groups.forEach(pts => { c.beginPath(); pts.forEach(([x, y], i) => i ? c.lineTo(x, y) : c.moveTo(x, y)); c.stroke(); });
    c.setLineDash([]);
    c.lineCap = 'round'; c.lineJoin = 'round'; c.shadowColor = 'rgba(0,0,0,.4)'; c.shadowBlur = 4; c.shadowOffsetY = 2;
    c.strokeStyle = '#f4f7f9'; c.lineWidth = 5;
    let k = 0;
    play.groups.forEach(pts => { c.beginPath(); let open = false;
      pts.forEach(([x, y]) => { if (play.covered[k++]) { if (!open) { c.moveTo(x, y); open = true; } else c.lineTo(x, y); } else open = false; });
      c.stroke(); });
    c.shadowBlur = 0; c.shadowOffsetY = 0;
    const start = play.flat[0];                               // the start point of the spline
    if (!play.covered[0]) { c.beginPath(); c.arc(start[0], start[1], 9, 0, Math.PI * 2); c.strokeStyle = '#5CC0F0'; c.lineWidth = 3; c.stroke(); }
  }
  const redraw = () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; drawSpline(); }); };
  function splineProgress() {
    const pct = Math.min(play.count / play.flat.length / GOAL_SPLINE, 1) * 100;
    sbar.style.width = pct + '%'; cage.dataset.progress = Math.round(pct);
    if (play.count / play.flat.length >= GOAL_SPLINE && !play.splineDone) {
      play.splineDone = true; shint.textContent = 'Spline locked in every groove. Nice work.';
      setTimeout(() => stage === 2 && setStage(3), 900);
    }
  }
  function afterCover() { redraw(); splineProgress(); }
  const toCanvas = e => { const r = splineCanvas.getBoundingClientRect(); return [(e.clientX - r.left) * W / r.width, (e.clientY - r.top) * H / r.height]; };
  splineCanvas.addEventListener('pointerdown', e => { if (stage !== 2) return; play.drawing = true; splineCanvas.setPointerCapture(e.pointerId); const [x, y] = toCanvas(e); if (cover(x, y)) afterCover(); });
  splineCanvas.addEventListener('pointermove', e => { if (!play.drawing || stage !== 2) return; const [x, y] = toCanvas(e); if (cover(x, y)) afterCover(); });
  const endDraw = () => { if (play) play.drawing = false; };
  splineCanvas.addEventListener('pointerup', endDraw); splineCanvas.addEventListener('pointercancel', endDraw);
  splineCanvas.addEventListener('keydown', e => {           // arrows walk the spline along the groove, 24 px a press
    const step = { ArrowRight: 6, ArrowDown: 6, ArrowLeft: -6, ArrowUp: -6 }[e.key];
    if (!step || stage !== 2) return; e.preventDefault();
    play.ki = Math.max(0, Math.min(play.flat.length - 1, play.ki + step));
    const [x, y] = play.flat[play.ki]; if (cover(x, y)) afterCover(); });
  cage.querySelector('.spline-do').addEventListener('click', () => { if (stage !== 2) return; play.flat.forEach(([x, y]) => cover(x, y)); afterCover(); });

  /* ----- stages ----- */
  function setStage(i) {
    stage = i; cage.dataset.stage = i;
    panes.forEach((p, k) => p.classList.toggle('on', k === paneFor[i]));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    skip.hidden = i >= 3; done.hidden = i < 3;
    if (i === 2) { drawSpline(); cage.dataset.progress = 0; sbar.style.width = '0%';
      shint.textContent = 'Drag along every groove, top and bottom of each bay, until the spline sits in the frame. Arrow keys work too.';
      splineCanvas.focus({ preventScroll: true }); }
    if (i === 3) { cage.dataset.progress = 100; buildCompare(); if (!reduce) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' }); }
  }

  function startGame() {
    if (obs) obs.disconnect();
    hostEl.innerHTML = '';
    game = ServiceGame({ root: hostEl, label: 'Cage panels: rip out the old screen, then stretch the new screen', W, H, reduce,
      drawBase: photoBase(assets.base), drawMask: imageMask(assets.mask),
      stages: [
        { name: 'Rip out the old screen', icon: '✂', hint: 'Drag across the torn panels to rip the old screen out.', mode: 'erase', radius: 40, goal: .9, strength: .7,
          fill: c => c.drawImage(play.tornSheet, 0, 0) },
        { name: 'Stretch the new screen', icon: '▦', hint: 'Brush the new mesh across the bare panels.', mode: 'paint', radius: 40, goal: .6,
          paint: sheetPainter(play.meshSheet) }
      ],
      doneText: 'New screen is in. Now spline it into the frame.',
      onDone: () => setTimeout(() => stage < 2 && setStage(2), 900) });
    // mirror the inner game's stage and progress onto the page (stage 0 rip out, 1 stretch)
    const inner = hostEl.querySelector('.sg-stage');
    obs = new MutationObserver(() => { if (stage >= 2) return;
      const s = +inner.dataset.stage || 0; if (s !== stage) setStage(s);
      cage.dataset.progress = inner.dataset.progress || 0; });
    obs.observe(inner, { attributes: true, attributeFilter: ['data-stage', 'data-progress'] });
  }

  function buildCompare() {
    const mk = over => { const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d');
      g.drawImage(assets.base, 0, 0, W, H); g.drawImage(over, 0, 0); return c; };
    const nw = mk(play.meshSheet), old = mk(play.tornSheet); old.className = 'old';
    cmpBox.replaceChildren(nw, old);
    cmpRange.value = 50; old.style.clipPath = 'inset(0 50% 0 0)';
  }
  cmpRange.addEventListener('input', () => { const old = cmpBox.querySelector('.old'); if (old) old.style.clipPath = `inset(0 ${100 - +cmpRange.value}% 0 0)`; });

  function reset() {
    play = newPlay(); setStage(0); startGame();
    shint.textContent = 'Drag across the torn panels to rip the old screen out.';
  }
  skip.addEventListener('click', () => { if (!play) return; play.flat.forEach(([x, y]) => cover(x, y)); setStage(3); });
  document.getElementById('again').addEventListener('click', () => { if (!assets) return; reset(); });

  /* lazy start: the game is built when the section scrolls into view */
  ScrollTrigger.create({ trigger: cage, start: 'top 85%', once: true, onEnter: () => assetsReady.then(reset) });
  addEventListener('load', () => ScrollTrigger.refresh());
})();
