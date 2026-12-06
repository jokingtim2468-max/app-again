/* Home page motion (GSAP + Lenis, bundled in vendor/) and the "Wash the car" game (ServiceGame + detailerStages from service-game.js). */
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
  /* counters: only values with a [data-count] are animated; bracketed placeholders stay as written */
  document.querySelectorAll('[data-count]').forEach(el => {
    const o = { v: 0 }, pre = el.dataset.pre || '', suf = el.dataset.suf || '';
    el.textContent = pre + '0' + suf;
    gsap.fromTo(o, { v: 0 }, { v: +el.dataset.count, duration: reduce ? 0 : 1.6, ease: 'power2.out',
      scrollTrigger: { trigger: el, start: 'top 90%', once: true }, onUpdate: () => el.textContent = pre + Math.round(o.v) + suf });
  });
  /* pinned steps with the photo that matches each step */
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

  /* ===== Wash the car: pre-rinse -> snow foam -> rinse off -> polish =====
     ServiceGame draws the stages; this page mirrors its state onto #fix (data-stage, data-progress)
     so the step list and the CTA follow the game. Starts when the game nears the screen. */
  const fix = document.getElementById('fix'); if (!fix) return;
  const mount = document.getElementById('service-game');
  const lis = document.querySelectorAll('.fx-steps li'), cta = fix.querySelector('.sg-cta');
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const assets = Promise.all(['img/car.jpg', 'img/car-mask.png', 'img/foam-detail.webp', 'img/mud.webp'].map(load));
  let started = false;
  function startWash() {
    if (started) return; started = true;
    assets.then(([car, mask, foam, mud]) => {
      ServiceGame({ root: mount, label: 'Car: pre-rinse, cover in snow foam, rinse, then polish by dragging across the car', W: 800, H: 600, reduce,
        drawBase: photoBase(car), drawMask: imageMask(mask),
        stages: detailerStages([foam], mud, null),
        doneText: 'Showroom shine. That is what a full detail looks like on your car.',
        onDone: () => { finished = true; mirror(); cta.hidden = false; if (!reduce) gsap.from(cta, { opacity: 0, y: 16, duration: .6, ease: 'power3.out' }); } });
      const st = mount.querySelector('.sg-stage');
      let finished = false;
      function mirror() { const s = +st.dataset.stage || 0; if (s === 0) { finished = false; cta.hidden = true; }
        fix.dataset.stage = s; fix.dataset.progress = finished ? 100 : st.dataset.progress || 0;
        lis.forEach((li, k) => li.className = finished || k < s ? 'done' : k === s ? 'now' : ''); }
      new MutationObserver(mirror).observe(st, { attributes: true, attributeFilter: ['data-stage', 'data-progress'] });
      mirror();
      ScrollTrigger.refresh();
    }).catch(e => { console.error(e); mount.innerHTML = '<p>The game could not load. Please refresh the page.</p>'; });
  }
  ScrollTrigger.create({ trigger: fix, start: 'top 110%', once: true, onEnter: startWash });
  addEventListener('load', () => ScrollTrigger.refresh());
})();
