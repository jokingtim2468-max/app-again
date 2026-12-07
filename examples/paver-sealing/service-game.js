/* Service game engine (copy from templates/hvac-site; changes: data-stage/progress are set at the end, keyBoost option for keyboard play, role=application): "do the real job" in steps over a canvas.
   Each stage has a mode: 'erase' (wipe a layer off) or 'paint' (brush a layer on).
   Progress is measured only inside the subject's mask (e.g. the car body).
   Mouse, touch and pen use pointer events; keyboard users get the "Do this step" button. */
function ServiceGame(opts) {
  const { root, W = 800, H = 420, drawBase, drawMask, stages, onDone, reduce } = opts;
  root.innerHTML = `
    <div class="sg-stage" role="application" aria-label="${opts.label || "Interactive game"}" style="touch-action:none;position:relative;max-width:${W}px;margin:auto;aspect-ratio:${W}/${H}">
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
  drawBase(base); m.shade = makeShade(base.canvas); m.holes = makeHoles(base.canvas); // foam and dirt take the photo's own light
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
    if (i >= stages.length) { stageEl.dataset.stage = i; stageEl.dataset.progress = 100; return finish(); } // site build: data-stage reaches stages.length at the end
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
      const g = c.createLinearGradient(sx, y, sx, y + len); g.addColorStop(0, 'rgba(0,0,0,.45)'); g.addColorStop(1, 'rgba(0,0,0,0)');
      c.shadowColor = '#000'; c.shadowBlur = 3; c.fillStyle = g; c.beginPath(); c.moveTo(sx - w, y); c.lineTo(sx + w, y); c.lineTo(sx + w * .4, y + len); c.lineTo(sx - w * .4, y + len); c.fill(); }
    if (reduce) return;
    for (let k = 0; k < 3; k++) drops.push({ x: x + (Math.random() - .5) * r * 1.6, y: y + (Math.random() - .5) * r * .8, vy: 5 + Math.random() * 20, r: 1.2 + Math.random() * 2, life: 1 });
    if (!dropRaf) dropRaf = requestAnimationFrame(drawDrops);
  }
  function drawDrops() { fx.clearRect(0, 0, W, H); drops.forEach(d => { d.vy = Math.min(d.vy + 1.5, 60); d.y += d.vy / 60; d.life -= .012; const a = Math.max(0, d.life);
      // a bead of water: faint dark rim, clear body, bright specular point (reads as water on paint, not a dot)
      fx.fillStyle = `rgba(0,0,0,${a * .18})`; fx.beginPath(); fx.ellipse(d.x, d.y + .6, d.r * .75, d.r * 1.5, 0, 0, Math.PI * 2); fx.fill();
      fx.fillStyle = `rgba(255,255,255,${a * .22})`; fx.beginPath(); fx.ellipse(d.x, d.y, d.r * .6, d.r * 1.35, 0, 0, Math.PI * 2); fx.fill();
      fx.fillStyle = `rgba(255,255,255,${a * .9})`; fx.beginPath(); fx.arc(d.x - d.r * .25, d.y - d.r * .6, Math.max(.6, d.r * .28), 0, Math.PI * 2); fx.fill(); });
    fx.globalCompositeOperation = 'destination-in'; fx.drawImage(m, 0, 0); fx.globalCompositeOperation = 'source-over'; // drops never leave the car
    drops = drops.filter(d => d.life > 0 && d.y < H); dropRaf = drops.length ? requestAnimationFrame(drawDrops) : (fx.clearRect(0, 0, W, H), 0); }
  function brush(x, y, R) {
    const s = stages[cur], c = ctxs[cur], r = R || s.radius;
    c.save(); c.globalCompositeOperation = s.mode === 'erase' ? 'destination-out' : 'source-over';
    c.beginPath(); c.rect(0, 0, W, H); c.clip(); // paint stays inside the mask:
    if (s.mode === 'paint') { c.globalCompositeOperation = 'source-over'; s.paint(c, x, y, r, false, m); c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); }
    else { const steps = last ? Math.ceil(Math.hypot(x - last.x, y - last.y) / (r / 3)) : 1;
      for (let k = 1; k <= steps; k++) { const t = k / steps, px = last ? last.x + (x - last.x) * t : x, py = last ? last.y + (y - last.y) * t : y;
        softErase(c, px, py, r * 1.25, s.strength || 1); if (s.rinse && k === steps) rinseFx(c, px, py, r); } }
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
  stageEl.tabIndex = 0; const kb = { x: W / 2, y: H / 2 }; const s0 = () => stages[cur];
  stageEl.addEventListener('keydown', e => { const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (!d || done || cur >= stages.length) return; e.preventDefault();
    /* keyboard: arrows move a bigger brush (keyBoost x its radius and step); the tool ring shows where it is */
    const k = opts.keyBoost || 1; kb.x = Math.max(0, Math.min(W, kb.x + d[0] * 24 * k)); kb.y = Math.max(0, Math.min(H, kb.y + d[1] * 24 * k));
    tool.style.transform = `translate(${kb.x * stageEl.clientWidth / W}px,${kb.y * stageEl.clientHeight / H}px) translate(-50%,-50%)`; tool.style.opacity = 1;
    brush(kb.x, kb.y, s0().radius * k); check(); });
  skipBtn.addEventListener('click', () => { while (cur < stages.length) complete(); });
  doBtn.addEventListener('click', () => { if (cur < stages.length) complete(); else restart(); });

  function finish() { if (done) return; cancelAnimationFrame(dropRaf); dropRaf = 0; drops = []; done = true; skipBtn.hidden = true; hint.textContent = opts.doneText; doBtn.textContent = 'Play again';
    bar.firstElementChild.style.width = '100%';
    if (reduce) return onDone && onDone();
    let t = 0; const sparks = Array.from({ length: 9 }, () => { const p = samples[Math.random() * samples.length | 0]; return { x: p % W, y: p / W | 0, d: Math.random() * .8 }; });
    (function anim() { t += 1 / 60; fx.clearRect(0, 0, W, H); fx.globalCompositeOperation = 'screen';
      sparks.forEach(s => { const k = Math.sin(Math.min(1, Math.max(0, (t - s.d) / .8)) * Math.PI); if (k <= 0) return; const r = 8 + 4 * k;
        const g = fx.createRadialGradient(s.x, s.y, 0, s.x, s.y, r); g.addColorStop(0, `rgba(255,255,255,${.75 * k})`); g.addColorStop(1, 'rgba(255,255,255,0)');
        fx.fillStyle = g; fx.fillRect(s.x - r, s.y - r, r * 2, r * 2); });
      fx.globalCompositeOperation = 'destination-in'; fx.drawImage(m, 0, 0); fx.globalCompositeOperation = 'source-over';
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
const pick = v => Array.isArray(v) ? v[Math.random() * v.length | 0] : v; // several real source photos: a different one each play
// Light map from the car photo: anything laid on the car is darkened in its shadows and kept bright in its reflections.
function makeShade(src) { const W = src.width, H = src.height, o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
  g.filter = 'grayscale(1) blur(2px)'; g.drawImage(src, 0, 0); g.filter = 'none'; const im = g.getImageData(0, 0, W, H), d = im.data;
  for (let i = 0; i < d.length; i += 4) { const v = 255 * (.66 + .34 * Math.pow(d[i] / 255, .6)); d[i] = d[i + 1] = d[i + 2] = v; } g.putImageData(im, 0, 0); return o; }
// Openings in the subject itself (grille, intakes, dark glass): foam and dirt cling less there, as in real life.
function makeHoles(src) { const W = src.width, H = src.height, o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
  g.filter = 'grayscale(1) blur(1.5px)'; g.drawImage(src, 0, 0); g.filter = 'none'; const im = g.getImageData(0, 0, W, H), d = im.data;
  for (let i = 0; i < d.length; i += 4) { const a = Math.max(0, Math.min(1, (60 - d[i]) / 40)); d[i] = d[i + 1] = d[i + 2] = 0; d[i + 3] = a * 255; } g.putImageData(im, 0, 0); return o; }
// Snow foam built on THIS car: thick on the panels, thinner in its real openings, real foam-photo detail from a random window, fresh drips each play.
function foamSheet(foamImg, W, H, m) { const b = maskBox(m);
  const o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
  g.fillStyle = '#f6f6f3'; g.fillRect(0, 0, W, H); // foam surface detail from plain real foam (no car parts in it), random offset/flip each play
  for (let i = 0; i < 90; i++) { const x = b[0] + Math.random() * b[2], y = b[1] + Math.random() * b[3], r = 10 + Math.random() * 28, k = Math.random() < .5; // lumpy volume: lit tops, soft undersides
    const gr = g.createRadialGradient(x - r * .3, y - r * .3, 0, x, y, r); gr.addColorStop(0, k ? 'rgba(255,255,255,.9)' : 'rgba(205,205,200,.35)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2); }
  const a = document.createElement('canvas'); a.width = W; a.height = H; const ag = a.getContext('2d');
  ag.globalAlpha = .98; ag.drawImage(m, 0, 0); ag.globalAlpha = 1; ag.globalCompositeOperation = 'destination-out';
  if (m.holes) { ag.globalAlpha = .45; ag.drawImage(m.holes, 0, 0); ag.globalAlpha = 1; }
  ag.globalAlpha = .5; // pores: gaps between real bubbles (random windows of the real foam photo), cut through so the paint shows
  for (let i = 0; i < 170; i++) { const sw = 40 + Math.random() * 60, sh = Math.min(foamImg.height, sw * .5), sx = Math.random() * (foamImg.width - sw), sy = Math.random() * (foamImg.height - sh);
    ag.save(); ag.translate(b[0] + Math.random() * b[2], b[1] + Math.random() * b[3]); ag.rotate((Math.random() - .5) * .6); ag.scale(Math.random() < .5 ? -1 : 1, 1);
    ag.drawImage(foamImg, sx, sy, sw, sh, -sw / 2, -sh / 2, sw, sh); ag.restore(); }
  ag.globalAlpha = 1;
  for (let i = 0; i < 6; i++) { const x = b[0] + Math.random() * b[2], y = b[1] + Math.random() * b[3], r = 30 + Math.random() * 60; // thinner patches where it has started to slide
    const gr = ag.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, 'rgba(0,0,0,.35)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); ag.fillStyle = gr; ag.fillRect(x - r, y - r, r * 2, r * 2); }
  for (let i = 0; i < 12 + Math.random() * 8; i++) { const x = b[0] + Math.random() * b[2], y = b[1] + b[3] * (.35 + Math.random() * .5), len = 25 + Math.random() * 60, w = 3 + Math.random() * 5;
    const gr = ag.createLinearGradient(0, y, 0, y + len); gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(.35, 'rgba(0,0,0,.55)'); gr.addColorStop(1, 'rgba(0,0,0,.1)');
    ag.fillStyle = gr; ag.filter = 'blur(1.5px)'; ag.beginPath(); ag.ellipse(x, y + len / 2, w, len / 2, 0, 0, Math.PI * 2); ag.fill(); }
  g.globalCompositeOperation = 'destination-in'; g.drawImage(a, 0, 0); return o; }
// Lay a texture sheet on the car so it looks photographed there: lit by the car's light, with a soft contact shadow under it.
function settle(sheet, m, shadow) { const W = sheet.width, H = sheet.height, t = document.createElement('canvas'); t.width = W; t.height = H; const g = t.getContext('2d');
  if (shadow) { g.save(); g.shadowColor = 'rgba(0,0,0,.35)'; g.shadowBlur = 5; g.shadowOffsetY = 3; g.drawImage(sheet, 0, 0); g.restore(); } else g.drawImage(sheet, 0, 0);
  if (m.shade) { g.globalCompositeOperation = 'multiply'; if (shadow) g.globalAlpha = .4; g.drawImage(m.shade, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = 'destination-in'; g.drawImage(sheet, 0, 0);
    if (shadow) { g.globalCompositeOperation = 'destination-over'; g.shadowColor = 'rgba(0,0,0,.3)'; g.shadowBlur = 5; g.shadowOffsetY = 3; g.drawImage(sheet, 0, 0); } }
  return t; }
// Every play looks different: a real texture sheet is redrawn with a random flip, offset, scale and tilt.
function randomSheet(img, W, H, box, aligned) { // aligned: the texture is shaped like the subject, so keep it lined up // box = [x, y, w, h] the sheet should roughly cover (e.g. the mask bbox)
  const o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
  const [bx, by, bw, bh] = box || [0, 0, W, H], s = aligned ? 1.02 + Math.random() * .04 : 1 + Math.random() * .18, j = aligned ? .02 : .12, flip = Math.random() < .5 ? -1 : 1;
  g.translate(bx + bw / 2 + (Math.random() - .5) * bw * j, by + bh / 2 + (Math.random() - .5) * bh * j);
  g.rotate((Math.random() - .5) * (aligned ? .015 : .08)); g.scale(flip * s, s);
  const f = aligned ? 1 : .72 + Math.random() * .28, sw = img.width * f, sh = img.height * f, sx = Math.random() * (img.width - sw), sy = Math.random() * (img.height - sh); // a random window of the real photo
  g.drawImage(img, sx, sy, sw, sh, -bw / 2, -bh / 2, bw, bh); return o; }
function maskBox(m) { const W = m.width, H = m.height, d = m.getContext('2d').getImageData(0, 0, W, H).data; let x0 = W, y0 = H, x1 = 0, y1 = 0;
  for (let y = 0; y < H; y += 2) for (let x = 0; x < W; x += 2) if (d[(y * W + x) * 4 + 3] > 128) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  return [x0, y0, x1 - x0, y1 - y0]; }
// Road film from a real photo of a dusty car (img/grime.webp), laid as one sheet over the car, randomised each play,
// plus heavier real-mud spray low down (img/mud.webp) like wheels throw it.
function grimeFill(grimeImg, mudImg) { return (c, W, H, m) => { const box = maskBox(m);
  c.globalAlpha = .9; c.drawImage(settle(randomSheet(pick(grimeImg), W, H, box), m), 0, 0); c.globalAlpha = 1;
  if (mudImg) { const lower = [box[0], box[1] + box[3] * .55, box[2], box[3] * .45]; const o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
    for (let i = 0; i < 26; i++) { const x = lower[0] + Math.random() * lower[2], y = lower[1] + Math.pow(Math.random(), .5) * lower[3], r = 14 + Math.random() * 30;
      const gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, 'rgba(0,0,0,.6)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.save(); g.translate(x, y); g.scale(1.8, .7); g.translate(-x, -y); g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2); g.restore(); }
    g.globalCompositeOperation = 'source-in'; g.fillStyle = g.createPattern(mudImg, 'repeat'); g.fillRect(0, 0, W, H); c.drawImage(o, 0, 0); }
  c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over'; }; }
// Grime from a real mud photo (img/mud.webp): soft splatter shapes filled with the photo's texture.
function mudFill(mudImg) { return (c, W, H, m) => {
  const o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
  for (let i = 0; i < 160; i++) { const x = Math.random() * W, y = H * (.25 + Math.pow(Math.random(), .6) * .75), r = 10 + Math.random() * 38; // heavier low down, like road spray
    const gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, 'rgba(0,0,0,.6)'); gr.addColorStop(.6, 'rgba(0,0,0,.35)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2); }
  g.globalCompositeOperation = 'source-in';
  g.fillStyle = g.createPattern(mudImg, 'repeat'); g.fillRect(0, 0, W, H);
  c.drawImage(o, 0, 0); c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over';
}; }
// Foam uses a real suds photo (img/foam.webp, see CREDITS.md), stamped through a soft round brush.
function foamPainter(foamImg) {
  // Spraying reveals the real foam photo; overlapping strokes never make it thicker than real foam.
  const rv = document.createElement('canvas'), rc = rv.getContext('2d'); let sheet = null;
  const paint = (c, x, y, r, all, m) => {
    const W = c.canvas.width, H = c.canvas.height;
    if (rv.width !== W) { rv.width = W; rv.height = H; }
    if (all) { rc.fillStyle = '#000'; rc.fillRect(0, 0, W, H); }
    else { const R = r * 1.4, g = rc.createRadialGradient(x, y, 0, x, y, R);
      g.addColorStop(0, 'rgba(0,0,0,.9)'); g.addColorStop(.6, 'rgba(0,0,0,.6)'); g.addColorStop(1, 'rgba(0,0,0,0)');
      rc.globalCompositeOperation = 'lighter'; rc.globalAlpha = .7; rc.fillStyle = g; rc.fillRect(x - R, y - R, R * 2, R * 2); }
    rc.globalAlpha = 1; rc.globalCompositeOperation = 'source-over';
    c.save(); c.globalCompositeOperation = 'source-over'; c.clearRect(0, 0, W, H); if (!sheet) sheet = settle(foamSheet(pick(foamImg), W, H, m), m, true); c.drawImage(sheet, 0, 0); // real foam photo, random flip/offset each play, already fitted to the car (see CREDITS)
    c.globalCompositeOperation = 'destination-in'; c.drawImage(rv, 0, 0); c.drawImage(m, 0, 0); c.restore();
  };
  paint.reset = () => { rc.clearRect(0, 0, rv.width, rv.height); sheet = null; };
  return paint;
}
function detailerStages(foamImg, mudImg, grimeImg) { return [
  { name: 'Pre-rinse', icon: '💦', hint: 'Pre-rinse the road grime: drag across the car.', mode: 'erase', radius: 38, goal: .9,
    fill: grimeImg ? grimeFill(grimeImg, mudImg) : mudImg ? mudFill(mudImg) : (c, W, H, m) => blotches(c, W, H, m, ['#5a3f1e', '#6b4f2a', '#4a3318'], 90, 25, 70) },
  { name: 'Snow foam', carryTo: 2, icon: '🧴', hint: 'Cover the car in snow foam.', mode: 'paint', radius: 40, goal: .6, paint: foamPainter(foamImg) },
  { name: 'Rinse off', icon: '🚿', hint: 'Wash the soap away with the hose.', mode: 'erase', radius: 34, goal: .9, rinse: true, strength: .55,
    fill: () => {} /* holds the foam you sprayed on */ },
  { name: 'Polish', icon: '✨', hint: 'Buff away the swirl marks for the shine.', mode: 'erase', radius: 32, goal: .9,
    fill: (c, W, H, m) => { c.fillStyle = 'rgba(220,220,220,.1)'; c.fillRect(0, 0, W, H); // dull haze
      // Real swirl marks show as fine circular scratches ringing each light reflection; centres differ every play.
      const box = maskBox(m); c.lineCap = 'round';
      for (let k = 0; k < 4 + (Math.random() * 3 | 0); k++) { const cx = box[0] + Math.random() * box[2], cy = box[1] + Math.random() * box[3] * .7;
        for (let i = 0; i < 70; i++) { const r = 6 + Math.random() * 90, a0 = Math.random() * 6.3;
          c.strokeStyle = `rgba(240,240,240,${(.32 - r / 400) * (.6 + Math.random() * .4)})`; c.lineWidth = .5 + Math.random() * .6;
          c.beginPath(); c.arc(cx, cy, r, a0, a0 + .3 + Math.random() * .9); c.stroke(); } }
      c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over'; } },
]; }
