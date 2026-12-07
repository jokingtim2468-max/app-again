/* "Build your cart": the home page game, and the first thing on the page.
   Step 1 clean the sand off (ServiceGame engine, real beach-sand photo).
   Step 2 dress the seats in the colour on the order sheet (colour dots).
   Step 3 fit the add-ons: pick one, then tap the spot it goes on.
   Mouse, touch, keyboard and "Skip to the result" all work at every stage. Play again deals a new order sheet. */
(() => {
  const fx = document.getElementById('fx'); if (!fx || typeof ServiceGame !== 'function') return;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const panes = fx.querySelectorAll('.fx-pane'), lis = document.querySelectorAll('.runway li');
  const done = fx.querySelector('.fx-done'), skip = document.querySelector('.fx-skip'), again = document.getElementById('again');
  const swatchBox = document.getElementById('swatches'), addBox = document.getElementById('addons'), spotBox = document.getElementById('spots');
  const seatHue = document.getElementById('seat-hue'), seatTarget = document.getElementById('seat-target');
  const hintSeat = document.getElementById('hint-seat'), hintAdd = document.getElementById('hint-add');
  const COLOURS = [{ name: 'forest green', hex: '#1F6F43' }, { name: 'candy red', hex: '#C8102E' }, { name: 'black', hex: '#1d1f1e' }, { name: 'pearl white', hex: '#eceff1' }];
  const ADDONS = [
    { id: 'light', name: 'LED light bar', where: 'the top of the roof frame', spot: [51.2, 27] },
    { id: 'lift', name: 'lift kit', where: 'under the front bumper', spot: [42.5, 79] },
    { id: 'seat', name: 'rear flip seat', where: 'the back of the cart', spot: [68, 63] }
  ];
  const shuffle = a => { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.random() * (i + 1) | 0; [a[i], a[j]] = [a[j], a[i]]; } return a; };
  const loadImg = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const assets = Promise.all([loadImg('img/cart.jpg'), loadImg('img/cart-mask.png'), loadImg('img/sand.jpg')])
    .then(([cart, mask, sand]) => ({ cart, mask, sand }));

  let stage = 0, started = false, target, seatPicked = null, picked = null, placed = {};

  function setStage(i) {
    stage = i; fx.dataset.stage = i;
    panes.forEach((p, k) => p.classList.toggle('on', k === i));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    done.hidden = i < 3; skip.hidden = i >= 3;
    if (i === 1) fx.dataset.progress = seatPicked === target.name ? 100 : 0;
    if (i === 2) fx.dataset.progress = Object.keys(placed).length / ADDONS.length * 100;
    if (i === 3) {
      document.getElementById('tdone').textContent = target.name;
      document.getElementById('adone').textContent = ADDONS.map(a => a.name).join(', ');
      fx.dataset.progress = 100;
      if (!reduce && window.gsap) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' });
      done.querySelector('.btn').focus({ preventScroll: true });
    }
  }

  /* step 1: the real ServiceGame engine. Starts when the game is about to be seen, never before. */
  function startGame() {
    if (started || stage !== 0) return; started = true;
    assets.then(a => ServiceGame({ root: document.getElementById('service-game'), label: 'Golf cart: drag across it to brush off the sand', W: 800, H: 600, reduce,
      drawBase: photoBase(a.cart), drawMask: imageMask(a.mask),
      stages: [{ name: 'Clean the sand', icon: '', hint: 'Brush the beach sand off the cart: drag across it.', mode: 'erase', radius: 34, goal: .85, strength: .5,
        fill: grimeFill([a.sand], null) }],
      doneText: 'Clean. Next, the seats.',
      onDone: () => setTimeout(() => stage === 0 && setStage(1), 900) }))
      .then(() => { const st = fx.querySelector('.sg-stage'); new MutationObserver(() => fx.dataset.progress = st.dataset.progress || 0).observe(st, { attributes: true }); })
      .catch(e => { console.error(e); document.getElementById('service-game').innerHTML = '<p class="pending">The sand step could not load. Use Skip to the result.</p>'; });
  }

  /* step 2: dress the seats in the colour on the order sheet */
  function pickSeat(c, btn) {
    if (stage !== 1) return;
    seatPicked = c.name; seatHue.style.background = c.hex;
    swatchBox.querySelectorAll('.swatch').forEach(b => b.setAttribute('aria-pressed', b === btn));
    if (c.name === target.name) {
      hintSeat.textContent = `Right. Seats in ${c.name}.`; fx.dataset.progress = 100;
      setTimeout(() => stage === 1 && setStage(2), 900);
    } else hintSeat.textContent = `Not ${c.name}. The order sheet says ${target.name}.`;
  }
  function buildSwatches() {
    swatchBox.innerHTML = '';
    shuffle(COLOURS).forEach(c => {
      const li = document.createElement('li'), b = document.createElement('button');
      b.type = 'button'; b.className = 'swatch'; b.setAttribute('aria-pressed', 'false');
      b.innerHTML = `<i style="background:${c.hex}"></i><span>${c.name[0].toUpperCase() + c.name.slice(1)}</span>`;
      b.addEventListener('click', () => pickSeat(c, b));
      li.append(b); swatchBox.append(li);
    });
  }

  /* step 3: choose an add-on, then tap its spot. Every chip and spot is a button, so keyboard works. */
  const chipBtns = {}, spotBtns = {};
  function sync() {
    ADDONS.forEach(a => {
      const c = chipBtns[a.id], s = spotBtns[a.id];
      if (c) { c.setAttribute('aria-pressed', picked === a.id); c.disabled = !!placed[a.id]; }
      if (s) { s.classList.toggle('on', !!placed[a.id]); s.textContent = placed[a.id] ? '✓' : '+'; s.setAttribute('aria-label', placed[a.id] ? a.name + ' fitted' : 'Fit the ' + a.name + ' here'); }
    });
    fx.dataset.progress = Math.round(Object.keys(placed).length / ADDONS.length * 100);
  }
  function place(id) {
    placed[id] = true; if (picked === id) picked = null; sync();
    const name = ADDONS.find(a => a.id === id).name;
    if (Object.keys(placed).length === ADDONS.length) { hintAdd.textContent = 'All three fitted.'; setTimeout(() => stage === 2 && setStage(3), 900); }
    else hintAdd.textContent = `Fitted the ${name}.`;
  }
  function tryPlace(id) {
    if (stage !== 2 || placed[id]) return;
    if (!picked) { hintAdd.textContent = 'Pick an add-on first, then tap its spot.'; return; }
    if (picked !== id) { const a = ADDONS.find(x => x.id === picked); hintAdd.textContent = `Not there. The ${a.name} goes on ${a.where}.`; return; }
    place(id);
  }
  function buildAddons() {
    addBox.innerHTML = ''; spotBox.innerHTML = '';
    Object.keys(chipBtns).forEach(k => delete chipBtns[k]); Object.keys(spotBtns).forEach(k => delete spotBtns[k]);
    shuffle(ADDONS).forEach(a => {
      const li = document.createElement('li'), b = document.createElement('button');
      b.type = 'button'; b.className = 'chip'; b.textContent = a.name[0].toUpperCase() + a.name.slice(1);
      b.addEventListener('click', () => { if (placed[a.id]) return; picked = picked === a.id ? null : a.id; hintAdd.textContent = picked ? `Now tap the spot for the ${a.name}.` : 'Pick an add-on, then tap its spot on the cart.'; sync(); });
      li.append(b); addBox.append(li); chipBtns[a.id] = b;
    });
    ADDONS.forEach(a => {
      const s = document.createElement('button');
      s.type = 'button'; s.className = 'spot'; s.style.left = a.spot[0] + '%'; s.style.top = a.spot[1] + '%';
      s.addEventListener('click', () => tryPlace(a.id));
      spotBox.append(s); spotBtns[a.id] = s;
    });
  }

  /* skip works at any time, even before the cleaning step has loaded */
  skip.addEventListener('click', () => {
    seatPicked = target.name; seatHue.style.background = target.hex;
    ADDONS.forEach(a => placed[a.id] = true); picked = null;
    setStage(3);
  });
  /* steps 2 and 3 can also be done by the "Do this step for me" buttons */
  document.querySelectorAll('.fx-do').forEach(b => b.addEventListener('click', () => {
    if (b.dataset.do === 'seat' && stage === 1) { const btn = [...swatchBox.querySelectorAll('.swatch')].find(x => x.textContent.toLowerCase().includes(target.name)); if (btn) btn.click(); }
    if (b.dataset.do === 'add' && stage === 2) { ADDONS.forEach(a => { if (!placed[a.id]) place(a.id); }); }
  }));
  again.addEventListener('click', () => { document.getElementById('service-game').innerHTML = ''; reset(); startGame(); });

  function reset() {
    started = false; seatPicked = null; picked = null; placed = {};
    target = COLOURS[Math.random() * COLOURS.length | 0];          // a different order sheet each play
    seatTarget.textContent = target.name;
    seatHue.style.background = 'transparent';
    hintSeat.textContent = 'Pick the seat colour on the order sheet.';
    hintAdd.textContent = 'Pick an add-on, then tap its spot on the cart.';
    buildSwatches(); buildAddons(); sync();
    setStage(0);
  }
  reset();
  /* lazy start: the cleaning game loads only when it is about to be seen */
  const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { startGame(); io.disconnect(); } }, { rootMargin: '300px 0px' });
  io.observe(fx);
})();
