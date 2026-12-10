/* Home motion (GSAP + ScrollTrigger + Lenis, from vendor/). Reduced motion keeps the page static, with the ruler at its final state. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const mk = document.getElementById('marker'), readout = document.getElementById('ruler-read'), val = document.getElementById('mk-val');
  if (typeof gsap === 'undefined') return;                         // libraries missing: the page still reads fine
  gsap.registerPlugin(ScrollTrigger);

  if (!reduce && typeof Lenis !== 'undefined') {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* headline lines rise out of their own masks on load */
  if (!reduce) {
    gsap.from('.headline .ln>span', { yPercent: 105, duration: 1.1, ease: 'expo.out', stagger: .14, delay: .1 });
    gsap.from('.sched tbody tr', { opacity: 0, y: 14, duration: .8, ease: 'power3.out', stagger: .12, delay: .6 });
    gsap.from('.intro-photo', { opacity: 0, duration: 1, ease: 'power2.out', delay: .2 });
    gsap.to('.intro-photo img', { yPercent: 6, ease: 'none', scrollTrigger: { trigger: '.intro-photo', start: 'top bottom', end: 'bottom top', scrub: true } });
  }

  /* the light ruler: one sample film's marker slides from 5% to 70% as the section scrolls past */
  const setMarker = v => {
    v = Math.round(v); mk.style.left = v + '%'; val.style.transform = `translateX(-${v}%)`; val.textContent = v + '% light in';
    readout.textContent = `Sample film: ${v}% light in. ` + (v < 12 ? 'Very dark, for privacy.'
      : v < 28 ? 'Dark.' : v < 43 ? 'Medium.' : v < 60 ? 'Light.' : 'Light, cuts heat and glare.');
  };
  if (reduce) setMarker(70);
  else ScrollTrigger.create({ trigger: '#scale', start: 'top 70%', end: 'bottom 35%', scrub: true,
    onUpdate: self => setMarker(5 + 65 * self.progress) });

  addEventListener('load', () => ScrollTrigger.refresh());
})();
