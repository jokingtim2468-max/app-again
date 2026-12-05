/* Service game engine: "do the real job" in steps over a canvas.
   Each stage has a mode: 'erase' (wipe a layer off) or 'paint' (brush a layer on).
   Progress is measured only inside the subject's mask (e.g. the car body).
   Mouse, touch and pen use pointer events; keyboard users get the "Do this step" button. */
function ServiceGame(opts) {
  const { root, W = 800, H = 420, drawBase, drawMask, stages, onDone, reduce } = opts;
  root.innerHTML = `
    <div class="sg-stage" style="position:relative;max-width:${W}px;margin:auto;aspect-ratio:${W}/${H}">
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
    </div>`;
  const $ = s => root.querySelector(s);
  const stageEl = $('.sg-stage'), layers = [...root.querySelectorAll('.sg-layer')];
  const base = $('.sg-base').getContext('2d'), fx = $('.sg-fx').getContext('2d');
  const ctxs = layers.map(c => c.getContext('2d', { willReadFrequently: true }));
  const tool = $('.sg-tool'), bar = $('.sg-bar'), hint = $('.sg-hint'), doBtn = $('.sg-do');
  const stepsLis = root.querySelectorAll('.sg-steps li');

  // mask -> sample points inside the subject (used for coverage %)
  const m = document.createElement('canvas'); m.width = W; m.height = H;
  const mc = m.getContext('2d'); drawMask(mc);
  const md = mc.getImageData(0, 0, W, H).data, samples = [];
  for (let y = 0; y < H; y += 6) for (let x = 0; x < W; x += 6) if (md[(y * W + x) * 4 + 3] > 128) samples.push(y * W + x);

  drawBase(base);
  stages.forEach((s, i) => { if (s.mode === 'erase') s.fill(ctxs[i], W, H, m); });

  let cur = 0, down = false, last = null, done = false;
  function coverage(i) {
    const d = ctxs[i].getImageData(0, 0, W, H).data; let n = 0;
    for (const p of samples) if (d[p * 4 + 3] > 40) n++;
    const filled = n / samples.length;
    return stages[i].mode === 'erase' ? 1 - filled : filled;
  }
  function setStage(i) {
    cur = i; stepsLis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    if (i >= stages.length) return finish();
    const s = stages[i]; hint.textContent = s.hint; tool.textContent = s.icon || '';
    tool.style.width = tool.style.height = s.radius * 2 * (stageEl.clientWidth / W) + 'px';
    update(0);
  }
  function update(p) { const pct = Math.round(Math.min(p / stages[cur].goal, 1) * 100);
    bar.firstElementChild.style.width = pct + '%'; bar.setAttribute('aria-valuenow', pct); }
  function brush(x, y) {
    const s = stages[cur], c = ctxs[cur];
    c.save(); c.globalCompositeOperation = s.mode === 'erase' ? 'destination-out' : 'source-over';
    c.beginPath(); c.rect(0, 0, W, H); c.clip(); // paint stays inside the mask:
    if (s.mode === 'paint') { c.globalCompositeOperation = 'source-over'; s.paint(c, x, y, s.radius); c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); }
    else { const steps = last ? Math.ceil(Math.hypot(x - last.x, y - last.y) / (s.radius / 3)) : 1;
      for (let k = 1; k <= steps; k++) { const t = k / steps, px = last ? last.x + (x - last.x) * t : x, py = last ? last.y + (y - last.y) * t : y;
        c.beginPath(); c.arc(px, py, s.radius, 0, Math.PI * 2); c.fill(); } }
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
  stageEl.addEventListener('pointerdown', e => { if (done || cur >= stages.length) return; down = true; last = null; stageEl.setPointerCapture(e.pointerId); const p = pos(e); brush(p.x, p.y); check(); });
  stageEl.addEventListener('pointermove', e => { const p = pos(e); tool.style.transform = `translate(${p.cx}px,${p.cy}px) translate(-50%,-50%)`; tool.style.opacity = 1;
    if (down) { brush(p.x, p.y); check(); } });
  stageEl.addEventListener('pointerup', () => { down = false; last = null; });
  stageEl.addEventListener('pointerleave', () => tool.style.opacity = 0);
  doBtn.addEventListener('click', () => { if (cur < stages.length) complete(); else restart(); });

  function finish() { done = true; hint.textContent = opts.doneText; doBtn.textContent = 'Play again';
    bar.firstElementChild.style.width = '100%';
    if (reduce) return onDone && onDone();
    let t = 0; const sparks = Array.from({ length: 28 }, () => { const p = samples[Math.random() * samples.length | 0]; return { x: p % W, y: p / W | 0, d: Math.random() * .6 }; });
    (function anim() { t += 1 / 60; fx.clearRect(0, 0, W, H);
      sparks.forEach(s => { const k = Math.sin(Math.max(0, t - s.d) * 5) * Math.max(0, 1 - (t - s.d)); if (k <= 0) return;
        fx.save(); fx.translate(s.x, s.y); fx.rotate(Math.PI / 4); fx.fillStyle = `rgba(255,255,255,${k})`;
        fx.fillRect(-1.5, -10 * k, 3, 20 * k); fx.fillRect(-10 * k, -1.5, 20 * k, 3); fx.restore(); });
      if (t < 1.8) requestAnimationFrame(anim); else { fx.clearRect(0, 0, W, H); onDone && onDone(); } })();
  }
  function restart() { done = false; doBtn.textContent = 'Do this step for me'; ctxs.forEach(c => c.clearRect(0, 0, W, H));
    stages.forEach((s, i) => { if (s.mode === 'erase') s.fill(ctxs[i], W, H, m); }); setStage(0); }
  addEventListener('resize', () => setStage(Math.min(cur, stages.length)));
  setStage(0);
  return { restart };
}

/* ---------- Example: car detailer ----------
   The base layer is a PHOTO (the business's own, or a generic free-license stock photo).
   The mask is a rough outline of the subject in canvas coordinates, so dirt and progress stay on it. */
function photoBase(img) { return c => c.drawImage(img, 0, 0, c.canvas.width, c.canvas.height); }
function polygonMask(points) { return c => { c.fillStyle = '#000'; c.beginPath(); points.forEach(([x, y], i) => i ? c.lineTo(x, y) : c.moveTo(x, y)); c.closePath(); c.fill(); }; }
const carOutline = [[324, 40], [522, 40], [560, 110], [624, 150], [700, 285], [692, 505], [196, 505], [184, 288], [240, 150], [288, 110]];
function blotches(c, W, H, mask, colors, count, rMin, rMax) {
  for (let i = 0; i < count; i++) { c.fillStyle = colors[i % colors.length]; c.beginPath();
    c.arc(Math.random() * W, Math.random() * H, rMin + Math.random() * (rMax - rMin), 0, Math.PI * 2); c.fill(); }
  c.globalCompositeOperation = 'destination-in'; c.drawImage(mask, 0, 0); c.globalCompositeOperation = 'source-over';
}
const detailerStages = [
  { name: 'Rinse', icon: '💦', hint: 'Rinse the mud off: drag across the car.', mode: 'erase', radius: 38, goal: .9,
    fill: (c, W, H, m) => blotches(c, W, H, m, ['#5a3f1e', '#6b4f2a', '#4a3318'], 90, 25, 70) },
  { name: 'Foam', carryTo: 2, icon: '🧴', hint: 'Cover it in snow foam.', mode: 'paint', radius: 34, goal: .85,
    paint: (c, x, y, r, all, m) => { if (all) { c.fillStyle = 'rgba(255,255,255,.92)'; c.fillRect(0, 0, c.canvas.width, c.canvas.height); c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over'; return; }
      for (let k = 0; k < 6; k++) { c.fillStyle = 'rgba(255,255,255,.9)'; c.beginPath(); c.arc(x + (Math.random() - .5) * r * 1.4, y + (Math.random() - .5) * r * 1.4, r * (.35 + Math.random() * .4), 0, Math.PI * 2); c.fill(); } } },
  { name: 'Wash', icon: '🧽', hint: 'Scrub the foam off with the mitt.', mode: 'erase', radius: 36, goal: .9,
    fill: (c, W, H, m) => {} /* filled by the foam you painted */ },
  { name: 'Polish', icon: '✨', hint: 'Buff away the swirl marks for the shine.', mode: 'erase', radius: 32, goal: .9,
    fill: (c, W, H, m) => { c.fillStyle = 'rgba(190,190,190,.55)'; c.fillRect(0, 0, W, H); blotches(c, W, H, m, ['rgba(150,150,150,.4)'], 40, 20, 50); } },
];
