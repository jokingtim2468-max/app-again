/* Motion layer (GSAP + ScrollTrigger + Lenis, bundled in vendor/). Everything here is optional:
   the page, the sizer and the game all work without it. Reduced motion turns off smooth scroll and tweens. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (!window.gsap || !window.ScrollTrigger) return;
  gsap.registerPlugin(ScrollTrigger);

  if (!reduce && window.Lenis) {
    const lenis = new Lenis({ lerp: .12 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000));
    gsap.ticker.lagSmoothing(0);
  }

  /* headline words rise in once */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim();
    el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: .9, ease: 'expo.out', stagger: .05, delay: .1 });
  });

  /* blocks fade up as they reach the reader */
  if (!reduce) {
    ScrollTrigger.batch('[data-reveal]', {
      start: 'top 90%', once: true,
      onEnter: els => gsap.fromTo(els, { opacity: 0, y: 22 }, { opacity: 1, y: 0, duration: .9, ease: 'power3.out', stagger: .08 })
    });
  }

  addEventListener('load', () => ScrollTrigger.refresh());
})();
