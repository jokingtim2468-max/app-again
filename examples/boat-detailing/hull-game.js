/* "Bring the hull back": rinse the salt -> scrub the waterline -> buff the oxidation.
   Runs on the ServiceGame engine in service-game.js. Behaviour is unchanged from the previous build. */
(() => {
  const gameRoot = document.getElementById('hull-game'); if (!gameRoot) return;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const assets = Promise.all(['img/hull.jpg', 'img/hull-mask.png', 'img/salt.webp', 'img/mud.webp', 'img/grime-1.webp'].map(load));

  /* the lowest h px of the hull: the band where the waterline scum sits */
  function waterlineBand(m, h) {
    const b = document.createElement('canvas'); b.width = m.width; b.height = m.height; const bc = b.getContext('2d');
    bc.drawImage(m, 0, 0); bc.globalCompositeOperation = 'destination-out'; bc.drawImage(m, 0, -h); return b; }

  /* salt crust: a real salt photo, scaled down so the crystals read as a fine crust, in random patches heavier low on the hull */
  function saltFill(img) { return (c, W, H, m) => {
    const k = W / 800, box = maskBox(m), o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
    for (let i = 0; i < 90 + (Math.random() * 40 | 0); i++) {
      const x = box[0] + Math.random() * box[2], y = box[1] + box[3] * (.1 + Math.pow(Math.random(), .6) * .9), r = (8 + Math.random() * 30) * k;
      const gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, 'rgba(0,0,0,.95)'); gr.addColorStop(.65, 'rgba(0,0,0,.75)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2); }
    const pat = g.createPattern(img, 'repeat');
    pat.setTransform(new DOMMatrix().translate(Math.random() * 400 * k, Math.random() * 300 * k).rotate(Math.random() * 360).scale((.2 + Math.random() * .08) * k));
    g.globalCompositeOperation = 'source-in'; g.fillStyle = pat; g.fillRect(0, 0, W, H);
    g.globalCompositeOperation = 'source-atop'; g.fillStyle = 'rgba(112,126,134,.4)'; g.fillRect(0, 0, W, H); // grey-blue crust, so it shows on white gelcoat
    c.drawImage(o, 0, 0); c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over'; }; }

  /* waterline scum: a real mud photo tiled in fine splatters, olive-tinted, only in a narrow band along the waterline */
  function scumFill(img) { return (c, W, H, m) => {
    const k = W / 800, band = waterlineBand(m, 56 * k), box = maskBox(m), o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
    for (let i = 0; i < 260; i++) {
      const x = box[0] + Math.random() * box[2], y = box[1] + box[3] * (.6 + Math.random() * .45), r = (6 + Math.random() * 20) * k;
      const gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, 'rgba(0,0,0,.9)'); gr.addColorStop(.6, 'rgba(0,0,0,.6)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2); }
    const pat = g.createPattern(img, 'repeat');
    pat.setTransform(new DOMMatrix().translate(Math.random() * 200 * k, Math.random() * 100 * k).rotate((Math.random() - .5) * 20).scale(.7 + Math.random() * .4));
    g.globalCompositeOperation = 'source-in'; g.fillStyle = pat; g.fillRect(0, 0, W, H);
    g.globalCompositeOperation = 'source-atop'; g.fillStyle = 'rgba(118,128,58,.45)'; g.fillRect(0, 0, W, H);
    c.drawImage(o, 0, 0); c.globalCompositeOperation = 'destination-in'; c.drawImage(band, 0, 0); c.globalCompositeOperation = 'source-over'; }; }

  /* oxidation: a real dust photo as a chalky ochre haze over the hull, plus random streaks that run along it */
  function oxidationFill(img) { return (c, W, H, m) => {
    const k = W / 800, box = maskBox(m), o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
    g.drawImage(settle(randomSheet(img, W, H, box, false), m), 0, 0);
    g.globalCompositeOperation = 'source-atop'; g.fillStyle = 'rgba(204,158,84,.5)'; g.fillRect(0, 0, W, H);
    g.globalCompositeOperation = 'source-over';
    for (let i = 0; i < 30; i++) { const x = box[0] + Math.random() * box[2] * .8, y = box[1] + box[3] * Math.random(), len = (60 + Math.random() * 180) * k;
      g.strokeStyle = `rgba(140,92,40,${.12 + Math.random() * .18})`; g.lineWidth = (2 + Math.random() * 4) * k;
      g.beginPath(); g.moveTo(x, y); g.lineTo(x + len, y + (Math.random() - .5) * 6); g.stroke(); }
    c.drawImage(o, 0, 0); c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over'; }; }

  let started = false;
  const cta = document.querySelector('#play .game-cta');
  function startHullGame() {
    if (started) return; started = true;
    assets.then(([hull, mask, salt, mud, grime]) => {
      ServiceGame({ root: gameRoot, label: 'Boat hull: rinse the salt, scrub the waterline and buff the oxidation by dragging across it', W: 800, H: 600, reduce,
        drawBase: photoBase(hull), drawMask: imageMask(mask),
        stages: [
          { name: 'Rinse off the salt', icon: '💧', hint: 'Rinse off the salt crust: drag across the hull.', mode: 'erase', radius: 36, goal: .9, strength: .6, rinse: true, early: true, fill: saltFill(salt) },
          { name: 'Scrub the waterline', icon: '🧽', hint: 'Scrub the waterline band where the water meets the hull.', mode: 'erase', radius: 34, goal: .85, strength: .6, early: true, fill: scumFill(mud) },
          { name: 'Buff the oxidation', icon: '✨', hint: 'Buff the chalky oxidation off the gelcoat.', mode: 'erase', radius: 32, goal: .85, strength: .5, early: true, fill: oxidationFill(grime) },
        ],
        doneText: 'Clean, white gelcoat. The protectant goes on next.',
        onDone: () => { if (cta) { cta.hidden = false; if (!reduce && window.gsap) gsap.from(cta, { opacity: 0, y: 16, duration: .6, ease: 'power3.out' }); } } });
      if (window.ScrollTrigger) ScrollTrigger.refresh();
    }).catch(e => { console.error(e); gameRoot.innerHTML = '<p>The hull game could not load. Use the booking button below.</p>'; });
  }
  /* lazy start: the game loads when it nears the screen (or straight away when GSAP is missing) */
  if (window.ScrollTrigger) ScrollTrigger.create({ trigger: gameRoot, start: 'top 110%', once: true, onEnter: startHullGame });
  else startHullGame();
})();
