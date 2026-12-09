/* Home page: hero mist that drifts off as you scroll, a split headline. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  gsap.registerPlugin(ScrollTrigger);
  if (!reduce) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* headline: each word rises into place once */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .07, delay: .1 });
  });

  /* signature: the mist lies over the house photo, then drifts off the arch as the visitor scrolls past the hero.
     Reduced motion keeps the mist where it is. */
  const arch = document.getElementById('arch');
  if (arch && !reduce) ScrollTrigger.create({ trigger: '.arrive', start: 'top top', end: 'bottom top', scrub: true,
    onUpdate: s => arch.style.setProperty('--d', s.progress.toFixed(3)) });

  addEventListener('load', () => ScrollTrigger.refresh());
})();
