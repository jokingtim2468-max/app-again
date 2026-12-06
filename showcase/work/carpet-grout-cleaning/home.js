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

  /* counters (only real figures carry data-count; this site has none yet) */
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

  /* grout dirt: a real mud photo and a real road-film photo, laid over the floor through the mask, lit by the floor photo */
  function groutDirt(mud, grime) { return (c, W, H, m) => { const box = [-40, -40, W + 80, H + 80]; // oversize so no clean edge shows
    c.globalAlpha = .85; c.drawImage(settle(randomSheet(mud, W, H, box), m), 0, 0);
    c.globalAlpha = .55; c.drawImage(settle(randomSheet(grime, W, H, box), m), 0, 0); c.globalAlpha = 1;
    c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over'; }; }
  /* ===== Clean the grout: one erase step over a real tile floor photo ===== */
  const root = document.getElementById('service-game'), wrap = document.getElementById('grout');
  if (!root || !wrap) return;
  const done = document.getElementById('grout-done'), skip = document.getElementById('grout-skip'), again = document.getElementById('again');
  let eng = null, loading = null, tileImg, maskImg, grimeImg, mudImg;
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const setDone = on => { done.hidden = !on; wrap.dataset.stage = on ? 1 : 0; if (!on) wrap.dataset.progress = 0; skip.hidden = on; };
  const showResult = () => { setDone(true); if (!reduce) gsap.from(done, { opacity: 0, y: 16, duration: .6, ease: 'power3.out' }); done.querySelector('.btn').focus({ preventScroll: true }); };
  function startGame() {
    if (loading || !done.hidden) return;
    loading = Promise.all(['img/tile-floor.jpg', 'img/tile-mask.png', 'img/grime-1.webp', 'img/mud.webp'].map(load))
      .then(([t, m, g, mu]) => { tileImg = t; maskImg = m; grimeImg = g; mudImg = mu; })
      .then(() => {
        eng = ServiceGame({ root, label: 'Tile floor: drag across the grout lines to clean them', W: 800, H: 533, reduce,
          drawBase: photoBase(tileImg), drawMask: imageMask(maskImg),
          stages: [{ name: 'Clean the grout', icon: '\u{1F9FD}', hint: 'Scrub the grout lines: drag across the floor.', mode: 'erase', radius: 40, goal: .8, strength: .35,
            fill: groutDirt(mudImg, grimeImg) }],
          doneText: 'Grout clean. Seal it next to keep the dirt out.',
          onDone: () => setTimeout(showResult, reduce ? 0 : 400) });
        const st = root.querySelector('.sg-stage');
        new MutationObserver(() => { if (done.hidden) wrap.dataset.progress = st.dataset.progress || 0; }).observe(st, { attributes: true });
        ScrollTrigger.refresh();
      })
      .catch(e => { console.error(e); root.innerHTML = '<p class="fx-hint">The game could not load. Use "Skip to the result" below.</p>'; });
  }
  // lazy start: load the game only when the section is near the screen
  new IntersectionObserver((es, o) => { if (es.some(e => e.isIntersecting)) { o.disconnect(); startGame(); } }, { rootMargin: '200px 0px' }).observe(document.getElementById('play'));
  // skip: uses the engine's own skip when it has loaded, otherwise shows the result straight away
  skip.addEventListener('click', () => { if (eng) root.querySelector('.sg-skip').click(); else showResult(); });
  // "Do this step for me" (engine button) after the finish ends: hide the result and reset the outer state
  root.addEventListener('click', e => { if (e.target.closest && e.target.closest('.sg-do') && !done.hidden) setDone(false); });
  again.addEventListener('click', () => { setDone(false); if (eng) eng.restart(); else startGame(); });
  addEventListener('load', () => ScrollTrigger.refresh());
})();
