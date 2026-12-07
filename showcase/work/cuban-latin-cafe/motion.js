/* Motion for the home and inner pages (GSAP + ScrollTrigger + Lenis, bundled in vendor/).
   Reduced motion: no smooth scroll, no parallax, no chalk-on; content shows at once. JS off: everything is visible. */
(() => {
  const root = document.documentElement;
  if (!window.gsap || !window.ScrollTrigger) { root.classList.remove('js'); return; }
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  gsap.registerPlugin(ScrollTrigger);

  if (!reduce && window.Lenis) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000));
    gsap.ticker.lagSmoothing(0);
  }

  /* the title is chalked on: each word rises out of its own mask */
  const h1 = document.querySelector('.cover h1');
  if (h1 && !reduce) {
    const txt = h1.textContent.trim();
    h1.setAttribute('aria-label', txt);
    h1.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    gsap.from(h1.querySelectorAll('.w > span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .08, delay: .1 });
    gsap.from('.chalkline', { scaleX: 0, duration: 1.3, ease: 'power3.out', delay: .45 });
  }

  /* the arched window drifts slowly as the board scrolls past */
  if (!reduce && document.querySelector('.window img')) {
    gsap.to('.window img', { yPercent: -8, ease: 'none', scrollTrigger: { trigger: '.cover', start: 'top top', end: 'bottom top', scrub: true } });
  }

  /* blocks fade in as they reach the screen (opacity only, so rotated prints keep their tilt) */
  const hide = root.classList.contains('js');
  if (hide) {
    ScrollTrigger.batch('[data-reveal]', {
      start: 'top 90%', once: true,
      onEnter: els => gsap.to(els, { opacity: 1, duration: reduce ? 0 : .9, ease: 'power2.out', stagger: reduce ? 0 : .08 })
    });
  }
  addEventListener('load', () => ScrollTrigger.refresh());
})();
