/* "Clean the grout" game: one erase step over a real tile photo. Engine: service-game.js (ServiceGame). */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const root = document.getElementById('service-game'), wrap = document.getElementById('grout');
  if (!root || !wrap) return;
  const done = document.getElementById('grout-done'), skip = document.getElementById('grout-skip'), again = document.getElementById('again');
  let eng = null, loading = null;

  /* the dirt: real mud and road-film photos laid through the mask, lit by the tile photo's own light */
  function groutDirt(mud, grime) { return (c, W, H, m) => { const box = [-40, -40, W + 80, H + 80]; // oversize so no clean edge shows
    c.globalAlpha = .85; c.drawImage(settle(randomSheet(mud, W, H, box), m), 0, 0);
    c.globalAlpha = .55; c.drawImage(settle(randomSheet(grime, W, H, box), m), 0, 0); c.globalAlpha = 1;
    c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over'; }; }

  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const setDone = on => { done.hidden = !on; wrap.dataset.stage = on ? 1 : 0; if (!on) wrap.dataset.progress = 0; skip.hidden = on; };
  const showResult = () => {
    setDone(true);
    if (!reduce && window.gsap) gsap.from(done, { opacity: 0, y: 16, duration: .6, ease: 'power3.out' });
    done.querySelector('.btn').focus({ preventScroll: true });
  };

  function startGame() {
    if (loading || !done.hidden) return;
    loading = Promise.all(['img/tile-floor.jpg', 'img/tile-mask.png', 'img/grime-1.webp', 'img/mud.webp'].map(load))
      .then(([t, m, g, mu]) => {
        eng = ServiceGame({ root, label: 'Tile floor: drag across the grout lines to clean them', W: 800, H: 533, reduce,
          drawBase: photoBase(t), drawMask: imageMask(m),
          stages: [{ name: 'Clean the grout', icon: '\u{1F9FD}', hint: 'Scrub the grout lines: drag across the floor.', mode: 'erase', radius: 40, goal: .8, strength: .35,
            fill: groutDirt(mu, g) }],
          doneText: 'Grout clean. Seal it next to keep the dirt out.',
          onDone: () => setTimeout(showResult, reduce ? 0 : 400) });
        const st = root.querySelector('.sg-stage');
        new MutationObserver(() => { if (done.hidden) wrap.dataset.progress = st.dataset.progress || 0; }).observe(st, { attributes: true });
        if (window.ScrollTrigger) ScrollTrigger.refresh();
      })
      .catch(e => { console.error(e); root.innerHTML = '<p class="fx-hint">The game could not load. Use "Skip to the result" below.</p>'; });
  }

  // lazy start: load the game only when the section is near the screen
  new IntersectionObserver((es, o) => { if (es.some(e => e.isIntersecting)) { o.disconnect(); startGame(); } }, { rootMargin: '200px 0px' }).observe(document.getElementById('game'));
  // skip: the engine's own skip once it has loaded, otherwise the result shows straight away
  skip.addEventListener('click', () => { if (eng) root.querySelector('.sg-skip').click(); else showResult(); });
  // "Do this step for me" after the finish: hide the result and reset the outer state
  root.addEventListener('click', e => { if (e.target.closest && e.target.closest('.sg-do') && !done.hidden) setDone(false); });
  again.addEventListener('click', () => { setDone(false); if (eng) eng.restart(); else startGame(); root.scrollIntoView({ block: 'nearest' }); });
})();
