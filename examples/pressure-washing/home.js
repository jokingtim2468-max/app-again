/* Home page motion (GSAP + Lenis, bundled in vendor/) and the "Blast the driveway" game. */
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

  /* counters: only real facts about this site (see the numbers section) */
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

  /* ===== Blast the driveway ===== */
  const game = document.getElementById('play'); if (!game) return;
  const root = document.getElementById('service-game'), payoff = document.getElementById('payoff');
  const stepList = game.querySelectorAll('.dw-steps li');
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const assets = Promise.all(['img/driveway-game.jpg', 'img/driveway-mask.png', 'img/grime-oil.webp', 'img/rust-stain.webp']
    .map(load)).then(([base, mask, grime, rust]) => ({ base, mask, grime, rust }));
  let started = false, snap = null;

  /* a tinted copy of the grime photo, used for the mildew on the curb edge */
  const mildewTexture = img => { const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const g = c.getContext('2d');
    g.drawImage(img, 0, 0); g.globalCompositeOperation = 'multiply'; g.fillStyle = 'rgb(168,172,160)'; g.fillRect(0, 0, c.width, c.height); return c; };

  /* the "before" picture for the slider: base + every grime layer as it was at the start of this play */
  const takeSnapshot = () => {
    snap = document.createElement('canvas'); snap.width = 800; snap.height = 600;
    const g = snap.getContext('2d'); root.querySelectorAll('.sg-base, .sg-layer').forEach(c => g.drawImage(c, 0, 0));
  };

  const setStep = i => stepList.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
  const showPayoff = () => {
    const box = payoff.querySelector('.ba'), before = payoff.querySelector('.ba-before'), handle = payoff.querySelector('.ba-handle');
    before.replaceChildren(); if (snap) { const c = snap.cloneNode(); c.getContext('2d').drawImage(snap, 0, 0); before.appendChild(c); }
    let p = 50; const set = v => { p = Math.max(0, Math.min(100, v)); before.style.clipPath = `inset(0 ${100 - p}% 0 0)`; handle.style.left = p + '%'; box.setAttribute('aria-valuenow', Math.round(p)); };
    set(50);
    box.onpointerdown = e => { box.setPointerCapture(e.pointerId); const mv = ev => { const r = box.getBoundingClientRect(); set((ev.clientX - r.left) / r.width * 100); };
      mv(e); box.onpointermove = mv; box.onpointerup = box.onpointercancel = () => { box.onpointermove = null; }; };
    box.onkeydown = e => { if (e.key === 'ArrowLeft') { set(p - 5); e.preventDefault(); } if (e.key === 'ArrowRight') { set(p + 5); e.preventDefault(); } };
    payoff.hidden = false; if (!reduce) gsap.from(payoff, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' });
  };

  const start = () => {
    if (started) return; started = true;
    assets.then(a => {
      const mildewTex = mildewTexture(a.grime);
      ServiceGame({ root, label: 'Driveway: wand the grime, rust and mildew off the slab', W: 800, H: 600, reduce,
        drawBase: photoBase(a.base), drawMask: imageMask(a.mask),
        stages: drivewayStages({ grime: [a.grime], rust: [a.rust], mildewTex }),
        doneText: 'Clean to the concrete. Drag the slider to compare.',
        onDone: () => showPayoff() });
      takeSnapshot();                       // the layers exist now, before any stroke
      /* "Play again" restarts the engine with new random grime: take a new "before" and hide the payoff */
      root.querySelector('.sg-do').addEventListener('click', () => {
        if (root.querySelector('.sg-stage').dataset.stage === '0') { takeSnapshot(); payoff.hidden = true; setStep(0); } });
      setStep(0);
      new MutationObserver(() => setStep(+root.querySelector('.sg-stage').dataset.stage || 0))
        .observe(root.querySelector('.sg-stage'), { attributes: true, attributeFilter: ['data-stage'] });
      ScrollTrigger.refresh();
    }).catch(e => { console.error(e); root.innerHTML = '<p>The driveway game could not load. Use the quote button below instead.</p>'; });
  };
  /* lazy start: when the game is on screen */
  new IntersectionObserver((es, io) => es.forEach(e => { if (e.isIntersecting) { io.disconnect(); start(); } }), { rootMargin: '0px 0px 40% 0px' }).observe(root);
  addEventListener('load', () => ScrollTrigger.refresh());
})();
