/* Home page motion (GSAP + Lenis, bundled in vendor/) and the "Bring the patio back" game. */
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

  /* pinned process: the steps swap while the photo stays put */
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

  /* ===== Bring the patio back: clean the grime -> seal. The offer appears only at the end. ===== */
  const host = document.getElementById('service-game'); if (!host) return;
  const done = document.querySelector('.fx-done'), lis = document.querySelectorAll('.fx-steps li');
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const assets = Promise.all(['img/paver-game.jpg', 'img/mud.webp', 'img/paver-mask.png'].map(load))
    .then(([photo, mud, mask]) => ({ photo, mud, mask }));
  let game = null;

  const setSteps = (stage) => lis.forEach((li, k) => li.className = k < stage ? 'done' : k === stage ? 'now' : '');
  function start() {
    host.innerHTML = ''; done.hidden = true; setSteps(0);
    assets.then(({ photo, mud, mask }) => {
      const sealed = sealedCopy(photo, 800, 600);
      game = ServiceGame({ root: host, label: 'Patio: clean the grime, then seal', W: 800, H: 600, reduce,
        drawBase: c => { c.filter = 'saturate(.3) brightness(1.08) contrast(.82)'; c.drawImage(photo, 0, 0, c.canvas.width, c.canvas.height); c.filter = 'none'; }, // the dull, faded patio
        drawMask: imageMask(mask),
        stages: pavingStages(mud, sealed),
        doneText: 'Sealed. The colour is back, with a wet-look shine.',
        onDone: () => { done.hidden = false; if (!reduce) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' }); done.querySelector('.btn').focus({ preventScroll: true }); } });
      const stageEl = host.querySelector('.sg-stage');
      new MutationObserver(() => setSteps(+stageEl.dataset.stage || 0)).observe(stageEl, { attributes: true, attributeFilter: ['data-stage'] });
      host.querySelector('.sg-do').addEventListener('click', () => { done.hidden = true; }); // "Play again" from the engine button hides the offer too
      ScrollTrigger.refresh();
    }).catch(e => { console.error(e); host.innerHTML = '<p>The game could not load. Refresh the page to try again.</p>'; });
  }
  document.getElementById('again').addEventListener('click', () => { done.hidden = true; if (game) game.restart(); setSteps(0); });
  start();
  addEventListener('load', () => ScrollTrigger.refresh());
})();
