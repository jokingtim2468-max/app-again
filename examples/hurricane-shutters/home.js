/* Home page motion (GSAP + Lenis, bundled in vendor/). The game lives in storm-game.js. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  gsap.registerPlugin(ScrollTrigger);
  if (!reduce) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* split headline into words (aria-label keeps the sentence for screen readers) */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .06, delay: .15 });
  });

  ScrollTrigger.batch('[data-reveal]', { start: 'top 90%', once: true,
    onEnter: els => gsap.to(els, { opacity: 1, y: 0, duration: reduce ? 0 : .9, ease: 'power3.out', stagger: .08 }) });

  /* hook: each line lights up as it reaches the middle of the screen */
  document.querySelectorAll('[data-lines] span').forEach(s => ScrollTrigger.create({ trigger: s, start: 'top 70%',
    onEnter: () => s.classList.add('lit'), onLeaveBack: () => s.classList.remove('lit') }));

  /* counter: one real fact (days in the Florida hurricane season, June 1 to November 30) */
  document.querySelectorAll('[data-count]').forEach(el => {
    const o = { v: 0 }, target = +el.dataset.count;
    gsap.fromTo(o, { v: 0 }, { v: target, duration: reduce ? 0 : 1.6, ease: 'power2.out',
      scrollTrigger: { trigger: el, start: 'top 90%', once: true }, onUpdate: () => el.textContent = Math.round(o.v) });
  });

  /* pinned steps on desktop: the photo stays, the step in view lights up */
  const pin = document.querySelector('.pin'), steps = gsap.utils.toArray('.pin .pstep');
  const act = i => steps.forEach((s, k) => s.classList.toggle('on', k === i));
  ScrollTrigger.matchMedia({
    '(min-width: 861px)': () => {
      if (reduce) return;
      pin.classList.add('pinned');
      act(0);
      ScrollTrigger.create({ trigger: pin, start: 'top top', end: '+=' + steps.length * 60 + '%', pin: true,
        onUpdate: s => act(Math.min(steps.length - 1, Math.floor(s.progress * steps.length))) });
      gsap.to('.hero>img', { yPercent: 12, ease: 'none', scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: true } });
      const track = document.querySelector('.h-track');
      gsap.to(track, { x: () => -(track.scrollWidth - innerWidth), ease: 'none',
        scrollTrigger: { trigger: '.h-wrap', pin: true, scrub: 1, invalidateOnRefresh: true, end: () => '+=' + (track.scrollWidth - innerWidth) } });
      return () => pin.classList.remove('pinned');
    },
    '(max-width: 860px)': () => steps.forEach((s, i) => ScrollTrigger.create({ trigger: s, start: 'top 60%', onEnter: () => act(i), onEnterBack: () => act(i) }))
  });

  if (matchMedia('(hover:hover)').matches && !reduce) document.querySelectorAll('.magnetic').forEach(b => {
    b.addEventListener('mousemove', e => { const r = b.getBoundingClientRect();
      gsap.to(b, { x: (e.clientX - r.left - r.width / 2) * .25, y: (e.clientY - r.top - r.height / 2) * .25, duration: .3 }); });
    b.addEventListener('mouseleave', () => gsap.to(b, { x: 0, y: 0, duration: .5, ease: 'power3.out' }));
  });

  addEventListener('load', () => ScrollTrigger.refresh());
})();
