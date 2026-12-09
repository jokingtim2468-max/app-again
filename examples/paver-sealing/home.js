/* Home page: headline split, reveals (GSAP + Lenis from vendor/), the swatch flips, and the matte / wet-look slider. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  gsap.registerPlugin(ScrollTrigger);
  if (!reduce) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* headline: words rise into place once */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .06, delay: .1 });
  });

  ScrollTrigger.batch('[data-reveal]', { start: 'top 90%', once: true,
    onEnter: els => gsap.to(els, { opacity: 1, y: 0, duration: reduce ? 0 : .9, ease: 'power3.out', stagger: .08, clearProps: 'transform' }) });

  /* ===== swatches: as found -> sealed. They seal in turn as the grid comes into view; tap, click or Enter flips one; hover previews on a mouse ===== */
  const grid = document.querySelector('.swatches'), tiles = [...grid.querySelectorAll('.swatch')], reset = document.getElementById('reset-sw');
  const setSealed = (el, on, by) => { el.classList.toggle('sealed', on); el.querySelector('.sw-btn').setAttribute('aria-pressed', on);
    if (by) el.dataset.by = by; else delete el.dataset.by; };
  const allSealed = () => tiles.every(t => t.classList.contains('sealed'));
  const syncReset = () => { reset.textContent = allSealed() ? 'Show all as found' : 'Seal all'; reset.setAttribute('aria-pressed', allSealed()); };

  ScrollTrigger.create({ trigger: grid, start: 'top 85%', once: true, onEnter: () => tiles.forEach((el, i) => {
    setTimeout(() => { setSealed(el, true); syncReset(); }, reduce ? 0 : 300 + i * 260); }) });

  tiles.forEach(el => {
    const b = el.querySelector('.sw-btn');
    b.addEventListener('click', () => {
      const on = el.dataset.by === 'hover' ? true : !el.classList.contains('sealed');   // a hover preview becomes a real seal on click
      setSealed(el, on); syncReset();
    });
    b.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse' && !reduce && !el.classList.contains('sealed')) setSealed(el, true, 'hover'); });
    b.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse' && el.dataset.by === 'hover') setSealed(el, false); });
  });
  reset.addEventListener('click', () => { const on = !allSealed(); tiles.forEach((el, i) => setTimeout(() => setSealed(el, on), reduce ? 0 : i * 90)); setTimeout(syncReset, reduce ? 0 : 560); });
  syncReset();

  /* ===== matte vs wet look: drag or use the arrow keys on the slider ===== */
  const cmp = document.getElementById('cmp'), rng = cmp.querySelector('input[type=range]');
  const sync = () => { cmp.style.setProperty('--p', rng.value + '%'); rng.setAttribute('aria-valuetext', rng.value < 50 ? 'more matte' : rng.value > 50 ? 'more wet look' : 'halfway'); };
  rng.addEventListener('input', sync); sync();

  addEventListener('load', () => ScrollTrigger.refresh());
})();
