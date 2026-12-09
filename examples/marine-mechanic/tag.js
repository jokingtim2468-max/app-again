/* Home page: motion (GSAP + Lenis, from vendor/) and the service-tag stamp that comes down on open and on request. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  gsap.registerPlugin(ScrollTrigger);

  if (!reduce) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* headline: words rise into place (no split when motion is reduced) */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .07, delay: .1 });
  });

  /* hero photo drifts a little as you scroll (desktop only) */
  ScrollTrigger.matchMedia({
    '(min-width: 921px)': () => {
      if (reduce) return;
      gsap.to('.cover-photo img', { yPercent: 8, ease: 'none', scrollTrigger: { trigger: '.cover', start: 'top top', end: 'bottom top', scrub: true } });
    }
  });

  /* the service tag: the stamp comes down on it when the page opens, and again on request */
  const stamp = document.getElementById('stamp'), again = document.getElementById('stamp-again');
  const stampIt = () => { stamp.classList.remove('go'); void stamp.offsetWidth; stamp.classList.add('go'); };
  if (!reduce) {
    stamp.classList.add('pre');
    const open = () => { stamp.classList.remove('pre'); stampIt(); };
    document.fonts && document.fonts.ready ? document.fonts.ready.then(() => setTimeout(open, 500)) : setTimeout(open, 700);
  } else stamp.classList.add('go');
  again.addEventListener('click', () => { stamp.classList.remove('pre'); stampIt(); });

  addEventListener('load', () => ScrollTrigger.refresh());
})();
