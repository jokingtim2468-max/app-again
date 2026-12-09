/* Home page motion (GSAP + Lenis from vendor/) and the season countdown. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  gsap.registerPlugin(ScrollTrigger);
  if (!reduce) {
    document.documentElement.classList.add('motion');
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* ---- season countdown, from the visitor's own date ----
     June 1 to November 30 is the hurricane season: during it the count is days left in the season,
     otherwise it counts down to the next June 1. Calendar days only, so daylight saving does not shift it. */
  const DAY = 864e5;
  const dayNum = d => Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / DAY;
  function seasonCount(now) {
    const y = now.getFullYear(), today = dayNum(now);
    const start = dayNum(new Date(y, 5, 1)), end = dayNum(new Date(y, 10, 30));
    if (today >= start && today <= end) {
      const left = end - today;
      return { n: left, label: left === 0 ? 'last day of the season' : `days left in the ${y} season` };
    }
    const next = today > end ? y + 1 : y;
    return { n: dayNum(new Date(next, 5, 1)) - today, label: `days until June 1, ${next}` };
  }
  const num = document.getElementById('cd-num'), lab = document.getElementById('cd-label');
  if (num && lab) {
    const c = seasonCount(new Date());
    lab.textContent = c.label;
    if (reduce) num.textContent = c.n;
    else { const o = { v: 0 }; gsap.to(o, { v: c.n, duration: 1.6, ease: 'power2.out', delay: .2, onUpdate: () => num.textContent = Math.round(o.v) }); }
  }

  /* split headline into words (aria-label keeps the sentence for screen readers) */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .05, delay: .1 });
  });

  ScrollTrigger.batch('[data-reveal]', { start: 'top 90%', once: true,
    onEnter: els => gsap.to(els, { opacity: 1, y: 0, duration: reduce ? 0 : .9, ease: 'power3.out', stagger: .08 }) });

  /* install timeline: the yellow rail fills as the visitor scrolls down the steps */
  if (!reduce) gsap.fromTo('#rail', { scaleY: 0 }, { scaleY: 1, ease: 'none',
    scrollTrigger: { trigger: '.track', start: 'top 75%', end: 'bottom 70%', scrub: true } });

  /* the radar sweep is decoration: a CSS animation that only runs while the dial is on screen;
     reduced motion turns it off in style.css */
  const sweep = document.querySelector('.sweep');
  if (sweep && 'IntersectionObserver' in window) {
    new IntersectionObserver(es => es.forEach(e => sweep.classList.toggle('on', e.isIntersecting))).observe(sweep.closest('.dial') || sweep);
  }

  addEventListener('load', () => ScrollTrigger.refresh());
})();
