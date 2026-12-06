/* Home page motion (GSAP + Lenis, bundled in vendor/) and the "Mow the lawn" game. */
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

  /* counters: real business facts, placeholders marked in the text */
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

  /* ===== Mow the lawn: mow the tall grass -> pull the weeds -> edge and clear the clippings ===== */
  const gameRoot = document.getElementById('lawn-game'); if (!gameRoot) return;
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const assets = Promise.all(['img/lawn-stripes.jpg', 'img/lawn-mask.png', 'img/tall-grass.jpg', 'img/weeds.jpg', 'img/clippings.jpg'].map(load));

  /* a random point inside the lawn, read from the mask's own pixels */
  const maskPixels = new WeakMap();
  function randomInLawn(m, box) {
    if (!maskPixels.has(m)) maskPixels.set(m, m.getContext('2d').getImageData(0, 0, m.width, m.height).data);
    const d = maskPixels.get(m);
    for (let t = 0; t < 500; t++) {
      const x = box[0] + Math.random() * box[2], y = box[1] + Math.random() * box[3];
      if (d[(Math.round(y) * m.width + Math.round(x)) * 4 + 3] > 128) return [x, y];
    }
    return [box[0] + box[2] / 2, box[1] + box[3] / 2];
  }
  /* tall grass: a real photo of overgrown grass over the whole lawn, a random window each play */
  function tallGrassFill(img) { return (c, W, H, m) => {
    c.drawImage(settle(randomSheet(img, W, H, maskBox(m), false), m), 0, 0);
    c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over'; }; }
  /* weeds: clumps of dandelions and clover at random spots on the lawn, each clump a few round cut-outs of the real weed photo */
  function weedsFill(img) { return (c, W, H, m) => {
    const box = maskBox(m), k = W / 800, clumps = document.createElement('canvas'); clumps.width = W; clumps.height = H;
    const g = clumps.getContext('2d'), n = 12 + (Math.random() * 6 | 0);
    g.fillStyle = '#000';
    for (let i = 0; i < n; i++) { const [cx, cy] = randomInLawn(m, box), spots = 5 + (Math.random() * 4 | 0);
      for (let j = 0; j < spots; j++) { const a = Math.random() * Math.PI * 2, d = Math.random() * 30 * k, r = (12 + Math.random() * 14) * k;
        g.beginPath(); g.arc(cx + Math.cos(a) * d, cy + Math.sin(a) * d, r, 0, Math.PI * 2); g.fill(); } }
    g.globalCompositeOperation = 'destination-in'; g.drawImage(m, 0, 0); g.globalCompositeOperation = 'source-over';
    c.filter = 'brightness(1.6) saturate(1.15)'; c.drawImage(randomSheet(img, W, H, box, false), 0, 0); c.filter = 'none'; // lifted so the dandelion heads read against the dark bokeh; no lawn shading
    c.globalCompositeOperation = 'destination-in'; c.drawImage(clumps, 0, 0); c.globalCompositeOperation = 'source-over'; }; }
  /* clippings: a real photo of cut grass lying on the lawn, a random window each play, kept inside the lawn */
  function clippingsFill(img) { return (c, W, H, m) => {
    c.drawImage(settle(randomSheet(img, W, H, maskBox(m), false), m), 0, 0);
    c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over'; }; }

  let started = false;
  const cta = document.querySelector('#play .game-cta');
  function startLawnGame() {
    if (started) return; started = true;
    assets.then(([stripes, mask, tall, weeds, clippings]) => {
      const lis = [...document.querySelectorAll('.fx-steps li')];
      ServiceGame({ root: gameRoot, label: 'Lawn: mow the tall grass, pull the weeds, clear the clippings', W: 800, H: 600, reduce,
        drawBase: photoBase(stripes), drawMask: imageMask(mask),
        stages: [
          { name: 'Mow the tall grass', icon: '🌾', hint: 'Mow the overgrown grass: drag across the patch to cut it back.', mode: 'erase', radius: 38, goal: .9, fill: tallGrassFill(tall) },
          { name: 'Pull the weeds', icon: '🌼', hint: 'Pull the dandelions and clover: drag over each clump.', mode: 'erase', radius: 28, goal: .85, fill: weedsFill(weeds) },
          { name: 'Edge and clear the clippings', icon: '🍃', hint: 'Blow the clippings off the lawn: drag across the cut grass.', mode: 'erase', radius: 40, goal: .9, rinse: true, fill: clippingsFill(clippings) },
        ],
        doneText: 'Stripes and clean edges. That is one visit.',
        onDone: () => { lis.forEach(li => li.className = 'done'); if (cta) { cta.hidden = false; if (!reduce) gsap.from(cta, { opacity: 0, y: 16, duration: .6, ease: 'power3.out' }); } } });
      /* the visible step list follows the engine's stage; all done at the result */
      const stageEl = gameRoot.querySelector('.sg-stage');
      const sync = () => { const i = +stageEl.dataset.stage; lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : ''); };
      new MutationObserver(sync).observe(stageEl, { attributes: true, attributeFilter: ['data-stage'] }); sync();
      ScrollTrigger.refresh();
    }).catch(e => { console.error(e); gameRoot.innerHTML = '<p>The lawn game could not load. Use the booking button below.</p>'; });
  }
  /* lazy start: the game loads when it nears the screen */
  ScrollTrigger.create({ trigger: gameRoot, start: 'top 110%', once: true, onEnter: startLawnGame });
  addEventListener('load', () => ScrollTrigger.refresh());
})();
