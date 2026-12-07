/* Home page: headline split, reveals (GSAP + Lenis from vendor/), the swatch flips, the matte / wet-look slider and the patio game. */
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

  /* ===== the patio game: starts when it scrolls near, so the page stays light until then ===== */
  const host = document.getElementById('service-game'), done = document.getElementById('done'), again = document.getElementById('again');
  let game = null, started = false;
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  function start() {
    if (started) return; started = true; host.innerHTML = '';
    Promise.all(['img/paver-game.jpg', 'img/paver-wet.jpg', 'img/paver-mask.png'].map(load))
      .then(([photo, dirt, mask]) => {
        const sealed = sealedCopy(photo, 800, 600);
        game = ServiceGame({ root: host, label: 'Patio: clean the grime, then seal', W: 800, H: 600, reduce, keyBoost: 2.6,
          drawBase: c => { c.filter = 'saturate(.3) brightness(1.08) contrast(.82)'; c.drawImage(photo, 0, 0, c.canvas.width, c.canvas.height); c.filter = 'none'; }, // the dull, faded patio
          drawMask: imageMask(mask),
          stages: pavingStages(dirt, sealed),
          doneText: 'Sealed. The colour is back, with a wet-look shine.',
          onDone: () => { done.hidden = false; if (!reduce) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' }); done.querySelector('.btn').focus({ preventScroll: true }); } });
        const stageEl = host.querySelector('.sg-stage');
        stageEl.setAttribute('aria-describedby', 'play-h');
        host.querySelector('.sg-do').addEventListener('click', () => { done.hidden = true; });
        ScrollTrigger.refresh();
      }).catch(e => { console.error(e); host.innerHTML = '<p>The game could not load. Refresh the page to try again.</p>'; });
  }
  again.addEventListener('click', () => { done.hidden = true; if (game) game.restart(); });
  const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); start(); } }, { rootMargin: '300px 0px' });
  io.observe(host);
  addEventListener('load', () => ScrollTrigger.refresh());
})();
