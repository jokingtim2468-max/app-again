/* Home page: motion (GSAP + Lenis from vendor/), and the sample tide chart. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  gsap.registerPlugin(ScrollTrigger);
  if (!reduce) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* headline: split into words so each one rises in */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .06, delay: .15 });
  });

  ScrollTrigger.batch('[data-reveal]', { start: 'top 90%', once: true,
    onEnter: els => gsap.to(els, { opacity: 1, y: 0, duration: reduce ? 0 : .9, ease: 'power3.out', stagger: .08 }) });

  if (matchMedia('(hover:hover)').matches && !reduce) document.querySelectorAll('.btn:not(.hold)').forEach(b => {
    b.addEventListener('mousemove', e => { const r = b.getBoundingClientRect();
      gsap.to(b, { x: (e.clientX - r.left - r.width / 2) * .15, y: (e.clientY - r.top - r.height / 2) * .15, duration: .3 }); });
    b.addEventListener('mouseleave', () => gsap.to(b, { x: 0, y: 0, duration: .5, ease: 'power3.out' }));
  });

  /* ===== hero: the sample tide chart with a bunk marker. Clear once the marker is above the curve. ===== */
  const sheet = document.getElementById('tide-sheet');
  if (sheet) {
    const MAXV = .748, CLEAR = MAXV + .06;          // highest point of the sample curve (0 to 1), plus a margin
    const yOf = v => 360 - v * 320;                 // chart y (viewBox 0 0 1200 400) for a level 0 to 1
    const bunk = document.getElementById('bunk-line'), tag = document.getElementById('bunk-tag');
    const input = document.getElementById('bunk-h'), out = document.getElementById('bunk-out'), read = document.getElementById('bunk-read');
    const curve = document.getElementById('tide-curve'), water = document.getElementById('tide-water');
    let tween = null;
    const setBunk = pct => {
      const v = Math.max(0, Math.min(100, Math.round(pct))) / 100, y = yOf(v);
      bunk.setAttribute('y1', y); bunk.setAttribute('y2', y);
      tag.setAttribute('transform', `translate(1140 ${y})`);
      input.value = Math.round(v * 100); out.textContent = Math.round(v * 100) + '%';
      const clear = v >= CLEAR;
      read.textContent = clear ? 'Clear. The bunks sit above the sample high tide.' : 'Under the water line. Raise the bunks until they clear the curve.';
      sheet.classList.toggle('is-clear', clear);
    };
    setBunk(reduce ? 84 : 20);   /* reduced motion: show the finished, clear state */
    input.addEventListener('input', () => { if (tween) tween.kill(); setBunk(+input.value); });
    document.getElementById('bunk-clear').addEventListener('click', () => { if (tween) tween.kill(); setBunk(84); });
    if (!reduce) {
      const len = curve.getTotalLength();
      curve.style.strokeDasharray = len; curve.style.strokeDashoffset = len;
      const draw = gsap.timeline({ scrollTrigger: { trigger: sheet, start: 'top 85%', once: true } });
      draw.to(curve, { strokeDashoffset: 0, duration: 1.6, ease: 'power2.inOut' }, 0)
          .from(water, { opacity: 0, duration: 1.2 }, .3);
      const obj = { v: 20 };
      tween = gsap.to(obj, { v: 84, duration: 1.8, delay: 1.4, ease: 'power2.inOut', onUpdate: () => setBunk(obj.v),
        scrollTrigger: { trigger: sheet, start: 'top 85%', once: true } });
    }
  }

  /* refresh the scroll positions once the fonts and photos have loaded */
  addEventListener('load', () => ScrollTrigger.refresh());
})();
