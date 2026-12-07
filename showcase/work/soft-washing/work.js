/* Work page: the visit as a route. The stop in view lights up, the photo follows it, and the line fills as you scroll. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const route = document.querySelector('.route'), trail = document.getElementById('trail');
  const stops = [...document.querySelectorAll('.stop')], imgs = [...document.querySelectorAll('.scene img')];

  const showStop = i => {
    stops.forEach((s, k) => s.classList.toggle('on', k <= i));
    imgs.forEach(img => img.classList.toggle('on', img.dataset.for.split(',').map(Number).includes(i)));
  };

  /* the photo follows whichever stop sits in the middle of the screen */
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) showStop(stops.indexOf(e.target)); }),
    { rootMargin: '-45% 0px -45% 0px' });
  stops.forEach(s => io.observe(s));
  showStop(0);

  /* the line fills from the top of the route to the bottom as the visitor scrolls through it */
  let tick = false;
  const fill = () => {
    tick = false;
    const r = route.getBoundingClientRect(), mid = innerHeight * .55;
    const p = Math.min(1, Math.max(0, (mid - r.top) / r.height));
    trail.style.setProperty('--p', p.toFixed(3));
  };
  if (!reduce) {
    addEventListener('scroll', () => { if (!tick) { tick = true; requestAnimationFrame(fill); } }, { passive: true });
    addEventListener('resize', fill);
    fill();
  } else {
    trail.style.setProperty('--p', 1);
  }
})();
