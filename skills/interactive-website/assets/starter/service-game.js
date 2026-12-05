/* Service game engine: "do the real job" in steps over a canvas.
   Each stage has a mode: 'erase' (wipe a layer off) or 'paint' (brush a layer on).
   Progress is measured only inside the subject's mask (e.g. the car body).
   Mouse, touch and pen use pointer events; keyboard users get the "Do this step" button. */
function ServiceGame(opts) {
  const { root, W = 800, H = 420, drawBase, drawMask, stages, onDone, reduce } = opts;
  root.innerHTML = `
    <div class="sg-stage" role="img" aria-label="${opts.label || "Interactive game"}" style="touch-action:none;position:relative;max-width:${W}px;margin:auto;aspect-ratio:${W}/${H}">
      <canvas class="sg-base" width="${W}" height="${H}"></canvas>
      ${stages.map(() => `<canvas class="sg-layer" width="${W}" height="${H}"></canvas>`).join('')}
      <canvas class="sg-fx" width="${W}" height="${H}" aria-hidden="true"></canvas>
      <div class="sg-tool" aria-hidden="true"></div>
    </div>
    <div class="sg-ui">
      <ol class="sg-steps">${stages.map(s => `<li>${s.name}</li>`).join('')}</ol>
      <div class="sg-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100"><span></span></div>
      <p class="sg-hint" role="status" aria-live="polite"></p>
      <button type="button" class="btn sg-do">Do this step for me</button>
      <button type="button" class="sg-skip">Skip to the result</button>
    </div>`;
  const $ = s => root.querySelector(s);
  const stageEl = $('.sg-stage'), layers = [...root.querySelectorAll('.sg-layer')];
  const base = $('.sg-base').getContext('2d'), fx = $('.sg-fx').getContext('2d');
  const ctxs = layers.map(c => c.getContext('2d', { willReadFrequently: true }));
  const skipBtn = $('.sg-skip'), tool = $('.sg-tool'), bar = $('.sg-bar'), hint = $('.sg-hint'), doBtn = $('.sg-do');
  const stepsLis = root.querySelectorAll('.sg-steps li');

  // mask -> sample points inside the subject (used for coverage %)
  const m = document.createElement('canvas'); m.width = W; m.height = H;
  const mc = m.getContext('2d'); drawMask(mc);
  const md = mc.getImageData(0, 0, W, H).data, samples = [];
  for (let y = 0; y < H; y += 6) for (let x = 0; x < W; x += 6) if (md[(y * W + x) * 4 + 3] > 128) samples.push(y * W + x);

  if (!samples.length) throw new Error('ServiceGame: mask is empty. The mask PNG needs the subject opaque in its alpha channel.');
  if (samples.length > 0.95 * (W / 6) * (H / 6)) console.warn('ServiceGame: mask covers almost the whole canvas. Is it an RGBA cutout?');
  drawBase(base);
  stages.forEach((s, i) => { if (s.mode === 'erase') s.fill(ctxs[i], W, H, m); });

  let cur = 0, down = false, last = null, done = false, lastP = 0, fxRaf = 0, activeId = null;
  const start = stages.map((s, i) => s.mode === 'erase' ? null : 0);
  function rawFilled(i) { const d = ctxs[i].getImageData(0, 0, W, H).data; let n = 0; for (const p of samples) if (d[p * 4 + 3] > 40) n++; return n / samples.length; }
  function coverage(i) {
    if (stages[i].mode === 'erase') { if (start[i] === null) start[i] = rawFilled(i) || 1; return 1 - rawFilled(i) / start[i]; }
    return rawFilled(i);
  }
  function setStage(i) {
    if (i >= stages.length) layers.forEach(l => l.style.visibility = 'visible');
    cur = i; stepsLis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    if (i >= stages.length) return finish();
    const s = stages[i]; hint.textContent = s.hint; tool.textContent = s.icon || '';
    tool.style.width = tool.style.height = s.radius * 2 * (stageEl.clientWidth / W) + 'px';
    layers.forEach((l, k) => l.style.visibility = k <= i ? 'visible' : 'hidden'); // later steps' mess appears on its own step
    stageEl.dataset.stage = i; update(0);
  }
  function update(p) { lastP = p; const pct = Math.round(Math.min(p / stages[cur].goal, 1) * 100);
    bar.firstElementChild.style.width = pct + '%'; bar.setAttribute('aria-valuenow', pct); stageEl.dataset.progress = pct; }
  const dab = document.createElement('canvas'), dc = dab.getContext('2d');
  function softErase(c, x, y, r, a = 1) { const g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, `rgba(0,0,0,${a})`); g.addColorStop(.6, `rgba(0,0,0,${a * .8})`); g.addColorStop(1, 'rgba(0,0,0,0)');
    c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2); }
  let drops = [], dropRaf = 0;
  function rinseFx(c, x, y, r) { // water streaks run down the panel and pull suds with them
    for (let k = 0; k < 2; k++) { const sx = x + (Math.random() - .5) * r * 1.6, len = 40 + Math.random() * 120, w = 3 + Math.random() * 6;
      const g = c.createLinearGradient(sx, y, sx, y + len); g.addColorStop(0, 'rgba(0,0,0,.9)'); g.addColorStop(1, 'rgba(0,0,0,0)');
      c.fillStyle = g; c.beginPath(); c.moveTo(sx - w, y); c.lineTo(sx + w, y); c.lineTo(sx + w * .4, y + len); c.lineTo(sx - w * .4, y + len); c.fill(); }
    if (reduce) return;
    for (let k = 0; k < 3; k++) drops.push({ x: x + (Math.random() - .5) * r * 2, y: y + (Math.random() - .5) * r, vy: 60 + Math.random() * 120, r: 1 + Math.random() * 2.5, life: 1 });
    if (!dropRaf) dropRaf = requestAnimationFrame(drawDrops);
  }
  function drawDrops() { fx.clearRect(0, 0, W, H); drops.forEach(d => { d.vy += 14; d.y += d.vy / 60; d.life -= .025;
      fx.fillStyle = `rgba(220,240,255,${Math.max(0, d.life) * .8})`; fx.beginPath(); fx.ellipse(d.x, d.y, d.r * .7, d.r * 1.6, 0, 0, Math.PI * 2); fx.fill(); });
    drops = drops.filter(d => d.life > 0 && d.y < H); dropRaf = drops.length ? requestAnimationFrame(drawDrops) : (fx.clearRect(0, 0, W, H), 0); }
  function brush(x, y) {
    const s = stages[cur], c = ctxs[cur];
    c.save(); c.globalCompositeOperation = s.mode === 'erase' ? 'destination-out' : 'source-over';
    c.beginPath(); c.rect(0, 0, W, H); c.clip(); // paint stays inside the mask:
    if (s.mode === 'paint') { c.globalCompositeOperation = 'source-over'; s.paint(c, x, y, s.radius, false, m); c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); }
    else { const steps = last ? Math.ceil(Math.hypot(x - last.x, y - last.y) / (s.radius / 3)) : 1;
      for (let k = 1; k <= steps; k++) { const t = k / steps, px = last ? last.x + (x - last.x) * t : x, py = last ? last.y + (y - last.y) * t : y;
        softErase(c, px, py, s.radius * 1.25, s.strength || 1); if (s.rinse && k === steps) rinseFx(c, px, py, s.radius); } }
    c.restore(); last = { x, y };
  }
  let checkQueued = false;
  function check() { if (checkQueued) return; checkQueued = true;
    requestAnimationFrame(() => { checkQueued = false; const p = coverage(cur); update(p); if (p >= stages[cur].goal) complete(); }); }
  function complete() { const s = stages[cur], c = ctxs[cur];
    if (s.mode === 'erase') c.clearRect(0, 0, W, H); else { s.paint(c, -1, -1, 0, true, m); }
    if (s.carryTo !== undefined) ctxs[s.carryTo].drawImage(layers[cur], 0, 0), c.clearRect(0, 0, W, H);
    down = false; last = null; setStage(cur + 1); }
  const pos = e => { const r = stageEl.getBoundingClientRect(); return { x: (e.clientX - r.left) * W / r.width, y: (e.clientY - r.top) * H / r.height, cx: e.clientX - r.left, cy: e.clientY - r.top }; };
  stageEl.addEventListener('pointerdown', e => { if (done || cur >= stages.length || activeId !== null) return; activeId = e.pointerId; down = true; last = null; stageEl.setPointerCapture(e.pointerId); const p = pos(e); brush(p.x, p.y); check(); });
  stageEl.addEventListener('pointermove', e => { const p = pos(e); tool.style.transform = `translate(${p.cx}px,${p.cy}px) translate(-50%,-50%)`; tool.style.opacity = 1;
    if (down && e.pointerId === activeId) { brush(p.x, p.y); check(); } });
  const lift = e => { if (e.pointerId !== activeId) return; activeId = null; down = false; last = null; };
  stageEl.addEventListener('pointerup', lift); stageEl.addEventListener('pointercancel', lift);
  stageEl.addEventListener('pointerleave', () => tool.style.opacity = 0);
  stageEl.tabIndex = 0; const kb = { x: W / 2, y: H / 2 };
  stageEl.addEventListener('keydown', e => { const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (!d || done || cur >= stages.length) return; e.preventDefault();
    kb.x = Math.max(0, Math.min(W, kb.x + d[0] * 24)); kb.y = Math.max(0, Math.min(H, kb.y + d[1] * 24)); brush(kb.x, kb.y); check(); });
  skipBtn.addEventListener('click', () => { while (cur < stages.length) complete(); });
  doBtn.addEventListener('click', () => { if (cur < stages.length) complete(); else restart(); });

  function finish() { if (done) return; cancelAnimationFrame(dropRaf); dropRaf = 0; drops = []; done = true; skipBtn.hidden = true; hint.textContent = opts.doneText; doBtn.textContent = 'Play again';
    bar.firstElementChild.style.width = '100%';
    if (reduce) return onDone && onDone();
    let t = 0; const sparks = Array.from({ length: 28 }, () => { const p = samples[Math.random() * samples.length | 0]; return { x: p % W, y: p / W | 0, d: Math.random() * .6 }; });
    (function anim() { t += 1 / 60; fx.clearRect(0, 0, W, H);
      sparks.forEach(s => { const k = Math.sin(Math.max(0, t - s.d) * 5) * Math.max(0, 1 - (t - s.d)); if (k <= 0) return;
        fx.save(); fx.translate(s.x, s.y); fx.rotate(Math.PI / 4); fx.fillStyle = `rgba(255,255,255,${k})`;
        fx.fillRect(-1.5, -10 * k, 3, 20 * k); fx.fillRect(-10 * k, -1.5, 20 * k, 3); fx.restore(); });
      if (t < 1.8) fxRaf = requestAnimationFrame(anim); else { fx.clearRect(0, 0, W, H); onDone && onDone(); } })();
  }
  function restart() { stages.forEach(st => st.paint && st.paint.reset && st.paint.reset()); cancelAnimationFrame(fxRaf); fx.clearRect(0, 0, W, H); skipBtn.hidden = false; start.fill(null); stages.forEach((s, i) => { if (s.mode !== 'erase') start[i] = 0; }); done = false; doBtn.textContent = 'Do this step for me'; ctxs.forEach(c => c.clearRect(0, 0, W, H));
    stages.forEach((s, i) => { if (s.mode === 'erase') s.fill(ctxs[i], W, H, m); }); setStage(0); }
  const onResize = () => { if (cur >= stages.length) return; const s = stages[cur]; tool.style.width = tool.style.height = s.radius * 2 * (stageEl.clientWidth / W) + 'px'; update(lastP); };
  addEventListener('resize', onResize);
  setStage(0);
  return { restart, destroy: () => { removeEventListener('resize', onResize); cancelAnimationFrame(fxRaf); } };
}

/* ---------- Example: car detailer ----------
   The base layer is a PHOTO (the business's own, or a generic free-license stock photo).
   The mask is a rough outline of the subject in canvas coordinates, so dirt and progress stay on it. */
function photoBase(img) { return c => c.drawImage(img, 0, 0, c.canvas.width, c.canvas.height); }
function imageMask(maskImg) { return c => c.drawImage(maskImg, 0, 0, c.canvas.width, c.canvas.height); } // PNG: subject opaque, background transparent
function polygonMask(points) { return c => { c.fillStyle = '#000'; c.beginPath(); points.forEach(([x, y], i) => i ? c.lineTo(x, y) : c.moveTo(x, y)); c.closePath(); c.fill(); }; } // fallback only
function blotches(c, W, H, mask, colors, count, rMin, rMax) {
  for (let i = 0; i < count; i++) { c.fillStyle = colors[i % colors.length]; c.beginPath();
    c.arc(Math.random() * W, Math.random() * H, rMin + Math.random() * (rMax - rMin), 0, Math.PI * 2); c.fill(); }
  c.globalCompositeOperation = 'destination-in'; c.drawImage(mask, 0, 0); c.globalCompositeOperation = 'source-over';
}
// Foam uses a real suds photo (img/foam.png, see CREDITS.md), stamped through a soft round brush.
function foamPainter(foamImg) {
  // Spraying reveals the real foam photo; overlapping strokes never make it thicker than real foam.
  const rv = document.createElement('canvas'), rc = rv.getContext('2d');
  const paint = (c, x, y, r, all, m) => {
    const W = c.canvas.width, H = c.canvas.height;
    if (rv.width !== W) { rv.width = W; rv.height = H; }
    if (all) { rc.fillStyle = '#000'; rc.fillRect(0, 0, W, H); }
    else { const R = r * 1.4, g = rc.createRadialGradient(x, y, 0, x, y, R);
      g.addColorStop(0, 'rgba(0,0,0,.9)'); g.addColorStop(.6, 'rgba(0,0,0,.6)'); g.addColorStop(1, 'rgba(0,0,0,0)');
      rc.fillStyle = g; rc.fillRect(x - R, y - R, R * 2, R * 2); }
    c.save(); c.globalCompositeOperation = 'source-over'; c.clearRect(0, 0, W, H); c.drawImage(foamImg, 0, 0, W, H);
    c.globalCompositeOperation = 'destination-in'; c.drawImage(rv, 0, 0); c.drawImage(m, 0, 0); c.restore();
  };
  paint.reset = () => rc.clearRect(0, 0, rv.width, rv.height);
  return paint;
}
function detailerStages(foamImg) { return [
  { name: 'Pre-rinse', icon: '💦', hint: 'Pre-rinse the road grime: drag across the car.', mode: 'erase', radius: 38, goal: .9,
    fill: (c, W, H, m) => blotches(c, W, H, m, ['#5a3f1e', '#6b4f2a', '#4a3318'], 90, 25, 70) },
  { name: 'Snow foam', carryTo: 2, icon: '🧴', hint: 'Cover the car in snow foam.', mode: 'paint', radius: 36, goal: .8, paint: foamPainter(foamImg) },
  { name: 'Rinse off', icon: '🚿', hint: 'Wash the soap away with the hose.', mode: 'erase', radius: 34, goal: .9, rinse: true, strength: .55,
    fill: () => {} /* holds the foam you sprayed on */ },
  { name: 'Polish', icon: '✨', hint: 'Buff away the swirl marks for the shine.', mode: 'erase', radius: 32, goal: .9,
    fill: (c, W, H, m) => { c.fillStyle = 'rgba(190,190,190,.55)'; c.fillRect(0, 0, W, H); blotches(c, W, H, m, ['rgba(150,150,150,.4)'], 40, 20, 50); } },
]; }
