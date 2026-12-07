/* "Power the house" game: place the generator, connect the transfer switch, test the switch.
   Plain DOM, no libraries, so it runs (and Skip works) even if the motion scripts fail to load. */
(() => {
  const root = document.getElementById('gen-game'); if (!root) return;
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const rnd = n => Math.random() * n | 0;
  const shuffle = a => { for (let i = a.length - 1; i > 0; i--) { const j = rnd(i + 1); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  const clamp = v => Math.max(0, Math.min(100, v));
  const panes = $$('.fx-pane', root), lis = $$('.fx-steps li'), done = $('.fx-done', root), skip = $('#skip');
  const scene = $('#scene'), gen = $('#gen'), pad = $('#pad'), zones = $$('[data-zone]', scene);
  const hints = [$('#h0'), $('#h1'), $('#h2')];
  const chips = $$('.chip-item', root), ports = $('#ports'), roomBox = $('#rooms'), lever = $('#lever');
  const ROOMS = ['Kitchen: fridge', 'Living room: AC', 'Bedroom: lights', 'Hallway: lights'];
  const PADS = [{ x: 17, y: 74 }, { x: 30, y: 82 }, { x: 10, y: 60 }];   // lawn left of the house, all outside the red zones
  let stage = 0, padSpot = 0, pos = { x: 86, y: 88 }, sel = null, connected = { gas: false, cable: false }, on = false, timers = [], drag = false;

  const hint = (i, t) => { if (hints[i]) hints[i].textContent = t; };
  const later = (fn, ms) => timers.push(setTimeout(fn, ms));
  const clearTimers = () => { timers.forEach(clearTimeout); timers = []; };

  function setStage(i) {
    stage = i; root.dataset.stage = i; root.dataset.progress = i === 3 ? 100 : Math.round(i / 3 * 100);
    panes.forEach((p, k) => p.classList.toggle('on', k === i));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    done.hidden = i < 3; skip.hidden = i >= 3;
    if (i === 3) { done.querySelector('.btn').focus({ preventScroll: true }); }
  }

  /* ---- step 1: place the generator ---- */
  function placeGen(x, y) { pos = { x: clamp(x), y: clamp(y) }; gen.style.left = pos.x + '%'; gen.style.top = pos.y + '%'; }
  const rectOf = el => el.getBoundingClientRect();
  function inPad() {
    const g = rectOf(gen), p = rectOf(pad), cx = g.left + g.width / 2, cy = g.top + g.height / 2;
    return cx > p.left && cx < p.right && cy > p.top && cy < p.bottom;
  }
  function hitsZone() {
    const g = rectOf(gen);
    return zones.some(z => { const r = rectOf(z); return g.left < r.right && g.right > r.left && g.top < r.bottom && g.bottom > r.top; });
  }
  function dropGen() {
    if (stage !== 0 || gen.classList.contains('set')) return false;
    if (hitsZone()) { hint(0, 'Too close to the doors, windows or AC units. Move it clear of the amber areas.'); return false; }
    if (!inPad()) { hint(0, 'Set it on the pad, away from the house.'); return false; }
    gen.classList.add('set'); pad.classList.add('ok');
    hint(0, 'Set on the pad, clear of the house. Good.');
    later(() => stage === 0 && setStage(1), 900);
    return true;
  }
  gen.style.touchAction = 'none';
  gen.addEventListener('pointerdown', e => { if (stage !== 0 || gen.classList.contains('set')) return; drag = true; gen.setPointerCapture(e.pointerId); gen.classList.add('drag'); e.preventDefault(); });
  gen.addEventListener('pointermove', e => { if (!drag) return; const r = rectOf(scene); placeGen((e.clientX - r.left) / r.width * 100, (e.clientY - r.top) / r.height * 100); });
  const endDrag = () => { if (!drag) return; drag = false; gen.classList.remove('drag'); dropGen(); };
  gen.addEventListener('pointerup', endDrag);
  gen.addEventListener('pointercancel', () => { drag = false; gen.classList.remove('drag'); });
  gen.addEventListener('keydown', e => {
    if (stage !== 0 || gen.classList.contains('set')) return;
    const s = e.shiftKey ? .5 : 2, m = { ArrowLeft: [-s, 0], ArrowRight: [s, 0], ArrowUp: [0, -s], ArrowDown: [0, s] }[e.key];
    if (m) { e.preventDefault(); placeGen(pos.x + m[0], pos.y + m[1]); hint(0, ''); }
    else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); dropGen(); }
  });

  /* ---- step 2: connect the two lines to their ports (click or drag) ---- */
  function tryConnect(port) {
    if (stage !== 1 || !port) return;
    if (!sel) { hint(1, 'Pick a line first, then press its port.'); return; }
    if (sel !== port) { hint(1, 'Wrong port for that line. Read the port labels.'); return; }
    connected[sel] = true;
    $(`.port[data-port="${sel}"]`, root).classList.add('on');
    $(`.chip-item[data-item="${sel}"]`, root).classList.add('done');
    sel = null; chips.forEach(c => c.setAttribute('aria-pressed', 'false'));
    if (connected.gas && connected.cable) { hint(1, 'Both lines connected. The switch is ready.'); later(() => stage === 1 && setStage(2), 800); }
    else hint(1, 'Connected. Now the other line.');
  }
  chips.forEach(c => {
    const pick = () => { if (connected[c.dataset.item] || stage !== 1) return; sel = c.dataset.item; chips.forEach(x => x.setAttribute('aria-pressed', String(x === c))); hint(1, 'Now press the matching port.'); };
    c.addEventListener('click', pick);
    c.addEventListener('pointerdown', e => { c.setPointerCapture(e.pointerId); pick(); });   /* capture so the release over a port still reaches this line */
    c.addEventListener('pointerup', e => { const t = document.elementFromPoint(e.clientX, e.clientY); const p = t && t.closest('.port'); if (p && sel) tryConnect(p.dataset.port); });
  });
  $$('.port', root).forEach(p => p.addEventListener('click', () => tryConnect(p.dataset.port)));

  /* ---- step 3: flip the switch, rooms come back one at a time ---- */
  function flip() {
    if (stage !== 2 || on) return;
    on = true; lever.setAttribute('aria-pressed', 'true'); lever.textContent = 'Switch: Generator';
    hint(2, 'Generator running. Power is coming back room by room.');
    const tiles = $$('.room', roomBox);
    tiles.forEach((t, i) => later(() => {
      t.classList.add('lit');
      if (i === tiles.length - 1) later(() => stage === 2 && setStage(3), 700);
    }, 700 + i * 650));
  }
  lever.addEventListener('click', flip);

  /* the "Do this step for me" button for whichever step is showing */
  function doStep() {
    if (stage === 0) { placeGen(PADS[padSpot].x, PADS[padSpot].y); dropGen(); }
    else if (stage === 1) { sel = 'gas'; tryConnect('gas'); sel = 'cable'; tryConnect('cable'); }
    else if (stage === 2) flip();
  }
  $$('.do', root).forEach(b => b.addEventListener('click', doStep));

  /* Skip: jump straight to the finished state, with every stage filled in */
  function showResult() {
    clearTimers();
    const sp = PADS[padSpot];
    placeGen(sp.x, sp.y); gen.classList.add('set'); pad.classList.add('ok');
    connected = { gas: true, cable: true }; $$('.port', root).forEach(p => p.classList.add('on')); chips.forEach(c => c.classList.add('done'));
    $$('.room', roomBox).forEach(t => t.classList.add('lit'));
    on = true; lever.setAttribute('aria-pressed', 'true'); lever.textContent = 'Switch: Generator';
    hint(0, 'Skipped to the result.'); hint(1, ''); hint(2, '');
    setStage(3);
  }
  skip.addEventListener('click', showResult);

  /* Play again: new pad spot, port order and room order each time */
  function reset() {
    clearTimers(); padSpot = rnd(PADS.length); const sp = PADS[padSpot];
    pad.style.left = sp.x + '%'; pad.style.top = sp.y + '%'; pad.classList.remove('ok');
    gen.classList.remove('set'); placeGen(86, 88);
    sel = null; on = false; connected = { gas: false, cable: false };
    chips.forEach(c => { c.classList.remove('done'); c.setAttribute('aria-pressed', 'false'); });
    $$('.port', root).forEach(p => p.classList.remove('on'));
    shuffle($$('.port', ports)).forEach(p => ports.appendChild(p));
    roomBox.innerHTML = ''; shuffle(ROOMS.slice()).forEach(name => { const d = document.createElement('div'); d.className = 'room'; d.textContent = name; roomBox.appendChild(d); });
    lever.setAttribute('aria-pressed', 'false'); lever.textContent = 'Switch: Grid';
    hint(0, 'Drag the generator onto the pad. Keep it clear of doors, windows and AC units.');
    hint(1, 'Gas goes to the gas port. The generator cable goes to the generator port.');
    hint(2, 'Grid power is out. Flip the transfer switch to the generator.');
    setStage(0);
  }
  $('#again', root).addEventListener('click', reset);
  reset();
})();
