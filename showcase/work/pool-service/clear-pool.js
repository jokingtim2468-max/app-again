/* "Clear the pool": skim the leaves, brush the tile line, shock the water until it clears.
   Built on ServiceGame (service-game.js). Same stage config and behaviour as before the redesign:
   mouse, touch, keyboard arrows, "Do this step for me", "Skip to the result" and "Play again". */
(() => {
  gsap.registerPlugin(ScrollTrigger);
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  /* ===== Clear the pool: skim the leaves -> brush the tile line -> shock the water ===== */
  const gameRoot = document.getElementById('pool-game'); if (!gameRoot) return;
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const LEAF_COUNT = 7;
  const assets = Promise.all(['img/pool.jpg', 'img/pool-mask.png', 'img/green-water.webp', 'img/algae-film.webp']
    .concat(Array.from({ length: LEAF_COUNT }, (_, k) => `img/leaf-${k + 1}.png`)).map(load));

  /* the mask's own pixels, read once, so leaves can be placed on the water only */
  const maskPixels = new WeakMap();
  function randomInWater(m, box) {
    if (!maskPixels.has(m)) maskPixels.set(m, m.getContext('2d').getImageData(0, 0, m.width, m.height).data);
    const d = maskPixels.get(m);
    for (let t = 0; t < 500; t++) {
      const x = box[0] + Math.random() * box[2], y = box[1] + Math.random() * box[3];
      if (d[(Math.round(y) * m.width + Math.round(x)) * 4 + 3] > 128) return [x, y];
    }
    return [box[0] + box[2] / 2, box[1] + box[3] / 2];
  }
  /* leaves: a random handful of real leaf cut-outs, each new play (count, spot, turn, size and flip) */
  function leavesFill(sprites) { return (c, W, H, m) => {
    const box = maskBox(m), k = W / 800, sheet = document.createElement('canvas'); sheet.width = W; sheet.height = H;
    const g = sheet.getContext('2d'), n = 9 + (Math.random() * 6 | 0);
    for (let i = 0; i < n; i++) { const img = pick(sprites), [x, y] = randomInWater(m, box), s = (1.1 + Math.random() * .7) * k, flip = Math.random() < .5 ? -1 : 1;
      g.save(); g.translate(x, y); g.rotate(Math.random() * Math.PI * 2); g.scale(flip * s, s); g.drawImage(img, -img.width / 2, -img.height / 2); g.restore(); }
    c.drawImage(settle(sheet, m, true), 0, 0);
    c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over'; }; }
  /* the mask shrunk inward: the band that runs along the tile line */
  function tileLineBand(m, r) {
    const W = m.width, H = m.height, e = document.createElement('canvas'); e.width = W; e.height = H; const ec = e.getContext('2d'); ec.drawImage(m, 0, 0);
    const t = document.createElement('canvas'); t.width = W; t.height = H; const tc = t.getContext('2d');
    for (let k = 0; k < 16; k++) { const a = k / 16 * Math.PI * 2; tc.clearRect(0, 0, W, H); tc.drawImage(m, Math.cos(a) * r, Math.sin(a) * r);
      ec.globalCompositeOperation = 'destination-in'; ec.drawImage(t, 0, 0); ec.globalCompositeOperation = 'source-over'; }
    const band = document.createElement('canvas'); band.width = W; band.height = H; const bc = band.getContext('2d');
    bc.drawImage(m, 0, 0); bc.globalCompositeOperation = 'destination-out'; bc.drawImage(e, 0, 0); return band; }
  /* algae film: a real photo of green film, lit by the pool's own light, only along the tile line */
  function algaeFill(img) { return (c, W, H, m) => {
    const band = tileLineBand(m, 24 * W / 800), sheet = settle(randomSheet(img, W, H, maskBox(m), false), m);
    c.drawImage(sheet, 0, 0);
    c.globalCompositeOperation = 'destination-in'; c.drawImage(band, 0, 0); c.globalCompositeOperation = 'source-over'; }; }
  /* green water: a real photo of green pool water over the whole pool, random window each play */
  function greenFill(img) { return (c, W, H, m) => {
    c.drawImage(settle(randomSheet(img, W, H, maskBox(m), false), m), 0, 0);
    c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over'; }; }

  let started = false;
  const cta = document.querySelector('#clear .game-cta');
  function startPoolGame() {
    if (started) return; started = true;
    assets.then(([pool, mask, green, algae, ...leaves]) => {
      ServiceGame({ root: gameRoot, label: 'Pool: skim the leaves, brush the tile line, shock the water until it clears', W: 800, H: 512, reduce,
        drawBase: photoBase(pool), drawMask: imageMask(mask),
        stages: [
          { name: 'Skim the leaves', icon: '🍃', hint: 'Skim the leaves off the surface: drag across the pool.', mode: 'erase', radius: 36, goal: .9, fill: leavesFill(leaves) },
          { name: 'Brush the tile line', icon: '🪥', hint: 'Brush the green film off the tile line along the edge.', mode: 'erase', radius: 34, goal: .85, strength: .6, fill: algaeFill(algae) },
          { name: 'Shock the water', icon: '⚡', hint: 'Shock the green water: drag across it until the tint lifts.', mode: 'erase', radius: 40, goal: .9, strength: .4, rinse: true, early: true, fill: greenFill(green) },
        ],
        doneText: 'Clear water. Blue all the way down.',
        onDone: () => { const stage = gameRoot.querySelector('.sg-stage'); if (stage) stage.dataset.progress = 100;
          if (cta) { cta.hidden = false; if (!reduce) gsap.from(cta, { opacity: 0, y: 16, duration: .6, ease: 'power3.out' }); } } });
      /* "Play again" hides the call to action again (capture phase: runs before the game restarts) */
      gameRoot.addEventListener('click', e => { if (cta && e.target.closest && e.target.closest('.sg-do') && e.target.textContent === 'Play again') cta.hidden = true; }, true);
      ScrollTrigger.refresh();
    }).catch(e => { console.error(e); gameRoot.innerHTML = '<p>The pool game could not load. Use the booking button below.</p>'; });
  }
  /* lazy start: the game loads when it nears the screen */
  ScrollTrigger.create({ trigger: gameRoot, start: 'top 110%', once: true, onEnter: startPoolGame });
  addEventListener('load', () => ScrollTrigger.refresh());
})();
