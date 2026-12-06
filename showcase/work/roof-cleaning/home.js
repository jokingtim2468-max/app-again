/* Home page motion (GSAP + Lenis, bundled in vendor/) and the "Fix the AC" game. */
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

  /* counters */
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

  /* ===== Lift the streaks: lift the algae streaks, soft-wash the cleaner on, rinse with water only ===== */
  const gameRoot = document.getElementById('roof-game'); if (!gameRoot) return;
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const assets = Promise.all(['img/roof.jpg', 'img/roof-mask.png', 'img/streaks.webp', 'img/foam.webp'].map(load));

  /* streak layer: a real photo of dark stains on a shingle roof, random window, flip and offset each play, lit by the roof's own light */
  function streakFill(img) { return (c, W, H, m) => {
    c.drawImage(settle(randomSheet(img, W, H, maskBox(m), false), m), 0, 0);
    c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over'; }; }

  let started = false;
  const cta = document.querySelector('#play .game-cta');
  function startRoofGame() {
    if (started) return; started = true;
    assets.then(([roof, mask, streaks, foam]) => {
      ServiceGame({ root: gameRoot, label: 'Roof: lift the black streaks, soft-wash the cleaner on, then rinse with water only', W: 800, H: 423, reduce,
        drawBase: photoBase(roof), drawMask: imageMask(mask),
        stages: [
          { name: 'Lift the streaks', icon: '🧽', hint: 'Lift the black streaks: drag across the stained shingles.', mode: 'erase', radius: 36, goal: .85, strength: .5, fill: streakFill(streaks) },
          { name: 'Soft-wash the cleaner', carryTo: 2, icon: '🧴', hint: 'Lay the cleaner on at low pressure: drag across the roof.', mode: 'paint', radius: 40, goal: .6, paint: foamPainter(foam) },
          { name: 'Gentle rinse', icon: '💧', hint: 'Rinse with water only, from the ridge down: drag across the roof.', mode: 'erase', radius: 34, goal: .85, rinse: true, strength: .55, fill: () => {} /* holds the cleaner you laid on */ },
        ],
        onDone: () => { if (cta) { cta.hidden = false; if (!reduce) gsap.from(cta, { opacity: 0, y: 16, duration: .6, ease: 'power3.out' }); } } });
      ScrollTrigger.refresh();
    }).catch(e => { console.error(e); gameRoot.innerHTML = '<p>The roof game could not load. Use the estimate button below.</p>'; });
  }
  /* lazy start: the game loads when it nears the screen */
  ScrollTrigger.create({ trigger: gameRoot, start: 'top 110%', once: true, onEnter: startRoofGame });
  addEventListener('load', () => ScrollTrigger.refresh());
})();
