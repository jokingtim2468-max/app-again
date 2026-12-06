/* Home page motion (GSAP + Lenis, bundled in vendor/) and the "Turn the unit" game.
   Steps (from the playbook): 1 sweep sand off the tile (erase), 2 wipe the counter spill (erase),
   3 make the bed with fresh linen (paint), 4 reset the checklist (drag the remote, pillows and keys). */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  gsap.registerPlugin(ScrollTrigger);
  if (!reduce) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* split headline into words */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .06, delay: .15 });
  });

  ScrollTrigger.batch('[data-reveal]', { start: 'top 90%', once: true,
    onEnter: els => gsap.to(els, { opacity: 1, y: 0, duration: reduce ? 0 : .9, ease: 'power3.out', stagger: .08 }) });

  /* hook: each line lights up as it reaches the middle of the screen */
  document.querySelectorAll('[data-lines] span').forEach(s => ScrollTrigger.create({ trigger: s, start: 'top 70%', onEnter: () => s.classList.add('lit'), onLeaveBack: () => s.classList.remove('lit') }));

  const pin = document.querySelector('.pin'), steps = gsap.utils.toArray('.pin .pstep'), photos = gsap.utils.toArray('.pin-photos img');
  const showPhoto = i => photos.forEach((p, k) => p.classList.toggle('on', k === i));
  ScrollTrigger.matchMedia({
    '(min-width: 861px)': () => {
      if (reduce) return;
      pin.classList.add('pinned');
      const act = i => { steps.forEach((s, k) => s.classList.toggle('on', k === i)); showPhoto(i); }; act(0);
      ScrollTrigger.create({ trigger: pin, start: 'top top', end: '+=' + steps.length * 60 + '%', pin: true,
        onUpdate: s => act(Math.min(steps.length - 1, Math.floor(s.progress * steps.length))) });
      gsap.to('.hero.h2>img', { yPercent: 12, ease: 'none', scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: true } });
      const track = document.querySelector('.h-track');
      gsap.to(track, { x: () => -(track.scrollWidth - innerWidth), ease: 'none',
        scrollTrigger: { trigger: '.h-wrap', pin: true, scrub: 1, invalidateOnRefresh: true, end: () => '+=' + (track.scrollWidth - innerWidth) } });
      return () => pin.classList.remove('pinned');
    },
    '(max-width: 860px)': () => { steps.forEach((s, i) => ScrollTrigger.create({ trigger: s, start: 'top 60%', onEnter: () => showPhoto(i), onEnterBack: () => showPhoto(i) })); }
  });

  if (matchMedia('(hover:hover)').matches && !reduce) document.querySelectorAll('.magnetic').forEach(b => {
    b.addEventListener('mousemove', e => { const r = b.getBoundingClientRect();
      gsap.to(b, { x: (e.clientX - r.left - r.width / 2) * .25, y: (e.clientY - r.top - r.height / 2) * .25, duration: .3 }); });
    b.addEventListener('mouseleave', () => gsap.to(b, { x: 0, y: 0, duration: .5, ease: 'power3.out' }));
  });

  /* ===== Turn the unit ===== */
  const fix = document.getElementById('fix'); if (!fix) return;
  const panes = fix.querySelectorAll('.fx-pane'), lis = document.querySelectorAll('.fx-steps li');
  const done = fix.querySelector('.fx-done'), skip = fix.querySelector('.fx-skip');
  let stage = 0; const built = [false, false, false, false]; const engines = [null, null, null, null]; const watchers = [];
  const TOTAL = 4;

  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const assets = Promise.all(['img/sand.jpg', 'img/floor.jpg', 'img/floor-mask.png', 'img/spill-crop.jpg', 'img/kitchen.jpg', 'img/counter-mask.png', 'img/linen.jpg', 'img/bed-crop.jpg', 'img/bed-crop-mask.png'].map(load))
    .then(([sand, floor, floorM, spill, kitchen, counterM, linen, bedCrop, bedM]) => ({ sand, floor, floorM, spill, kitchen, counterM, linen, bedCrop, bedM }));

  /* linen painter: a real linen photo, random window and tilt each play, revealed by the brush and clipped to the bed */
  function linenPainter(img) {
    const rv = document.createElement('canvas'), rc = rv.getContext('2d'); let sheet = null;
    const paint = (c, x, y, r, all, m) => {
      const W = c.canvas.width, H = c.canvas.height;
      if (rv.width !== W) { rv.width = W; rv.height = H; }
      if (all) { rc.globalCompositeOperation = 'source-over'; rc.fillStyle = '#000'; rc.fillRect(0, 0, W, H); }
      else { const R = r * 1.3, g = rc.createRadialGradient(x, y, 0, x, y, R);
        g.addColorStop(0, 'rgba(0,0,0,.9)'); g.addColorStop(.6, 'rgba(0,0,0,.6)'); g.addColorStop(1, 'rgba(0,0,0,0)');
        rc.globalCompositeOperation = 'lighter'; rc.globalAlpha = .7; rc.fillStyle = g; rc.fillRect(x - R, y - R, R * 2, R * 2); }
      rc.globalAlpha = 1; rc.globalCompositeOperation = 'source-over';
      c.save(); c.globalCompositeOperation = 'source-over'; c.clearRect(0, 0, W, H);
      if (!sheet) sheet = settle(randomSheet(img, W, H, maskBox(m), true), m, true);
      c.drawImage(sheet, 0, 0);
      c.globalCompositeOperation = 'destination-in'; c.drawImage(rv, 0, 0); c.drawImage(m, 0, 0); c.restore();
    };
    paint.reset = () => { rc.clearRect(0, 0, rv.width, rv.height); sheet = null; };
    return paint;
  }

  function watch(root) {
    const st = root.querySelector('.sg-stage'); if (!st) return;
    new MutationObserver(() => { if (stage < 4) fix.dataset.progress = st.dataset.progress || 0; }).observe(st, { attributes: true });
  }
  function advance(i) { if (stage !== i) return; setStage(i + 1); }
  function fail(root, e) { console.error(e); root.innerHTML = '<p>This step could not load. Use "Skip to the result" below.</p>'; }

  function startSweep() { if (built[0]) return; built[0] = true;
    assets.then(a => { if (stage !== 0) return; engines[0] = ServiceGame({ root: document.getElementById('g-sand'), label: 'Tile floor: sweep the sand off', W: 800, H: 600, reduce,
      drawBase: photoBase(a.floor), drawMask: imageMask(a.floorM),
      stages: [{ name: 'Sweep the sand', icon: '🧹', hint: 'Sweep the sand off the tile. Drag across the floor.', mode: 'erase', radius: 34, goal: .9, strength: .8, fill: mudFill(a.sand) }],
      doneText: 'Floor swept. Next, the kitchen counter.', onDone: () => setTimeout(() => advance(0), 800) });
      watch(document.getElementById('g-sand')); ScrollTrigger.refresh(); })
      .catch(e => fail(document.getElementById('g-sand'), e)); }

  /* coffee spill: brown splashes on the counter, with the real spill photo's texture laid over them */
  function spillFill(img) { return (c, W, H, m) => {
    const o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d'), box = maskBox(m);
    for (let i = 0; i < 34; i++) { const x = box[0] + Math.random() * box[2], y = box[1] + Math.random() * box[3], r = 9 + Math.random() * 30;
      const gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, 'rgba(118,72,30,.95)'); gr.addColorStop(.7, 'rgba(146,96,46,.9)'); gr.addColorStop(1, 'rgba(146,96,46,0)');
      g.fillStyle = gr; g.beginPath(); g.ellipse(x, y, r * 1.7, r * .8, (Math.random() - .5), 0, Math.PI * 2); g.fill(); }
    g.globalCompositeOperation = 'source-atop'; g.globalAlpha = .6; g.fillStyle = g.createPattern(img, 'repeat'); g.fillRect(0, 0, W, H); g.globalAlpha = 1;
    c.drawImage(o, 0, 0); c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over';
  }; }

  function startSpill() { if (built[1]) return; built[1] = true;
    assets.then(a => { if (stage !== 1) return; engines[1] = ServiceGame({ root: document.getElementById('g-spill'), label: 'Kitchen counter: wipe up the coffee spill', W: 800, H: 600, reduce,
      drawBase: photoBase(a.kitchen), drawMask: imageMask(a.counterM),
      stages: [{ name: 'Wipe the spill', icon: '🧽', hint: 'Wipe the spill off the counter. Drag across it.', mode: 'erase', radius: 30, goal: .85, strength: .9, fill: spillFill(a.spill) }],
      doneText: 'Counter wiped. Next, the bed.', onDone: () => setTimeout(() => advance(1), 800) });
      watch(document.getElementById('g-spill')); ScrollTrigger.refresh(); })
      .catch(e => fail(document.getElementById('g-spill'), e)); }

  function startLinen() { if (built[2]) return; built[2] = true;
    assets.then(a => { if (stage !== 2) return; engines[2] = ServiceGame({ root: document.getElementById('g-linen'), label: 'Bed: put fresh linen on', W: 800, H: 600, reduce,
      drawBase: photoBase(a.bedCrop), drawMask: imageMask(a.bedM),
      stages: [{ name: 'Make the bed', icon: '🛏️', hint: 'Lay fresh linen on the bed. Brush across it.', mode: 'paint', radius: 46, goal: .6, paint: linenPainter(a.linen) }],
      doneText: 'Bed made with fresh linen. Last, the checklist.', onDone: () => setTimeout(() => advance(2), 800) });
      watch(document.getElementById('g-linen')); ScrollTrigger.refresh(); })
      .catch(e => fail(document.getElementById('g-linen'), e)); }

  /* step 4: reset the checklist. Three items go back to random spots each play; drag, click, or use the keyboard. */
  const ITEMS = ['Remote', 'Pillows', 'Keys'];
  const SPOTS = [[10, 53, 'Window ledge'], [72, 60, 'Bed top'], [49, 66, 'Lamp table'], [30, 79, 'Bed foot'], [86, 38, 'Wall shelf']];
  const room = document.getElementById('vr-room'), pool = document.getElementById('vr-pool'), vrHint = document.getElementById('vr-hint');
  let zones = [], zoneOf = {}, placed = {}, selected = null, aim = 0;
  function buildChecklist() {
    room.querySelectorAll('.vr-zone').forEach(z => z.remove());
    const pickSpots = SPOTS.slice().sort(() => Math.random() - .5).slice(0, 3);
    const order = ITEMS.slice().sort(() => Math.random() - .5);
    zones = pickSpots.map(([x, y, label], k) => { const z = document.createElement('div'); z.className = 'vr-zone'; z.style.left = x + '%'; z.style.top = y + '%'; z.dataset.item = order[k]; z.setAttribute('aria-hidden', 'true'); z.title = label; room.appendChild(z); return z; });
    zoneOf = {}; zones.forEach(z => zoneOf[z.dataset.item] = z); placed = {}; selected = null; aim = 0;
    pool.querySelectorAll('.vr-chip').forEach(c => { c.classList.remove('placed', 'sel'); c.disabled = false; c.style.transform = ''; c.setAttribute('aria-pressed', 'false'); });
    zones.forEach(z => z.classList.remove('aim', 'filled'));
    vrHint.textContent = 'Put each item back in a spot. Drag it, or press it and use the arrow keys, then Enter.';
    fix.dataset.progress = 0;
  }
  function dropInto(item, zone) {
    if (!zone) return false;
    if (zone.dataset.item === item) {
      placed[item] = true; zone.classList.add('filled'); zone.textContent = '✓';
      const chip = pool.querySelector(`[data-item="${item}"]`); chip.classList.add('placed'); chip.disabled = true; chip.setAttribute('aria-pressed', 'true');
      fix.dataset.progress = Math.round(Object.keys(placed).length / ITEMS.length * 100);
      vrHint.textContent = `${item} is back in its spot.`;
      if (Object.keys(placed).length === ITEMS.length) { vrHint.textContent = 'Checklist ticked.'; setTimeout(() => advance(3), 700); }
      return true;
    }
    vrHint.textContent = `Not that spot for the ${item.toLowerCase()}. Try another.`; return false;
  }
  function select(chip) { pool.querySelectorAll('.vr-chip').forEach(c => { c.classList.toggle('sel', c === chip); c.setAttribute('aria-pressed', c === chip ? 'true' : 'false'); });
    selected = chip.dataset.item; aim = 0; showAim(); vrHint.textContent = `${selected}: use the arrow keys to choose a spot, then press Enter.`; }
  function showAim() { zones.forEach((z, k) => z.classList.toggle('aim', k === aim)); }
  function startChecklist() { if (built[3]) return; built[3] = true; buildChecklist(); }

  pool.querySelectorAll('.vr-chip').forEach(chip => {
    chip.draggable = false;
    chip.addEventListener('click', () => { if (stage !== 3 || chip.disabled) return; if (!chip.dataset.dragged) select(chip); chip.dataset.dragged = ''; });
    chip.addEventListener('keydown', e => { if (stage !== 3 || selected !== chip.dataset.item) return;
      if (e.key === 'ArrowRight' || e.key === 'ArrowDown') { e.preventDefault(); aim = (aim + 1) % zones.length; showAim(); }
      if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') { e.preventDefault(); aim = (aim + zones.length - 1) % zones.length; showAim(); }
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); if (dropInto(chip.dataset.item, zones[aim])) selected = null; } });
    chip.addEventListener('pointerdown', e => {
      if (stage !== 3 || chip.disabled) return; e.preventDefault(); /* no native text-drag, which would cancel the pointer */ const sx = e.clientX, sy = e.clientY; let moved = false; chip.setPointerCapture(e.pointerId);
      const mv = ev => { const dx = ev.clientX - sx, dy = ev.clientY - sy; if (!moved && Math.hypot(dx, dy) < 6) return; moved = true; chip.style.transform = `translate(${dx}px,${dy}px)`; };
      const up = ev => { chip.removeEventListener('pointermove', mv); chip.removeEventListener('pointerup', up); chip.removeEventListener('pointercancel', up);
        if (!moved) return; chip.dataset.dragged = '1';
        const hit = zones.find(z => { const r = z.getBoundingClientRect(); return ev.clientX > r.left && ev.clientX < r.right && ev.clientY > r.top && ev.clientY < r.bottom; });
        chip.style.transform = ''; if (!dropInto(chip.dataset.item, hit)) { /* snapped back */ }
        if (placed[chip.dataset.item]) { chip.dataset.dragged = ''; } };
      chip.addEventListener('pointermove', mv); chip.addEventListener('pointerup', up); chip.addEventListener('pointercancel', up);
    });
  });
  document.getElementById('vr-do').addEventListener('click', () => { if (stage !== 3) return; ITEMS.forEach(i => { if (!placed[i]) dropInto(i, zoneOf[i]); }); });

  function setStage(i) {
    stage = i; fix.dataset.stage = i; fix.dataset.progress = 0;
    panes.forEach((p, k) => p.classList.toggle('on', k === i));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    done.hidden = i < TOTAL; skip.hidden = i >= TOTAL;
    if (i >= TOTAL) { skipAll = false; fix.dataset.progress = 100; if (!reduce) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' }); done.querySelector('.btn').focus({ preventScroll: true }); return; }
    if (i === 0) startSweep(); if (i === 1) startSpill(); if (i === 2) startLinen(); if (i === 3) startChecklist();
    if (skipAll) setTimeout(() => skipStep(i), 60);
  }
  function reset() {
    skipAll = false;
    [0, 1, 2].forEach(k => { if (engines[k] && engines[k].destroy) engines[k].destroy(); engines[k] = null; built[k] = false; });
    ['g-sand', 'g-spill', 'g-linen'].forEach(id => document.getElementById(id).innerHTML = '');
    built[3] = false; setStage(0);
  }

  /* skip: runs every remaining step through its own engine (or the checklist), so one press reaches the result */
  let skipAll = false;
  function skipStep(i) {
    if (!skipAll || stage !== i || i >= TOTAL) return;
    if (i === 3) { ITEMS.forEach(it => { if (!placed[it]) dropInto(it, zoneOf[it]); }); return; }
    let tries = 0;
    const go = () => { if (stage !== i) return; const b = panes[i].querySelector('.sg-skip');
      if (b) return b.click();
      if (++tries > 40) { skipAll = false; return setStage(TOTAL); }
      setTimeout(go, 100); };
    go();
  }
  skip.addEventListener('click', () => { skipAll = true; skipStep(stage); });
  document.getElementById('again').addEventListener('click', reset);
  reset();
  addEventListener('load', () => ScrollTrigger.refresh());
})();
