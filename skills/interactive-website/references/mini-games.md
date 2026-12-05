# Visitor mini-games

Every game: keyboard + touch + mouse, ends with a CTA, lazy-inits on scroll, honest about demo prizes.

Lazy init helper:
```js
function onVisible(el, fn) {
  new IntersectionObserver((es, o) => { if (es[0].isIntersecting) { fn(); o.disconnect(); } }).observe(el);
}
```

## 1. Spin-to-win wheel (canvas + button)

```html
<section class="game" id="wheel-game">
  <canvas id="wheel" width="400" height="400" aria-hidden="true"></canvas>
  <button id="spin">Spin the wheel</button>
  <p id="wheel-result" role="status" aria-live="polite"></p>
  <small>Demo prizes — connect a real coupon system before launch.</small>
</section>
```
```js
const prizes = [
  { label: '10% off', weight: 3 }, { label: 'Free shipping', weight: 3 },
  { label: '15% off', weight: 2 }, { label: 'Try again', weight: 3 },
  { label: '25% off', weight: 1 }, { label: 'Free gift', weight: 1 }];
const colors = ['#ff5a36', '#ffd23f', '#3bceac', '#0ead69', '#540d6e', '#ee4266'];
const cv = document.getElementById('wheel'), cx = cv.getContext('2d');
const seg = 2 * Math.PI / prizes.length; let rot = 0;
function draw() {
  cx.clearRect(0, 0, 400, 400); cx.save(); cx.translate(200, 200); cx.rotate(rot);
  prizes.forEach((p, i) => {
    cx.beginPath(); cx.moveTo(0, 0); cx.arc(0, 0, 190, i * seg, (i + 1) * seg); cx.fillStyle = colors[i % colors.length]; cx.fill();
    cx.save(); cx.rotate(i * seg + seg / 2); cx.fillStyle = '#fff'; cx.font = 'bold 18px system-ui';
    cx.textAlign = 'right'; cx.fillText(p.label, 170, 6); cx.restore();
  });
  cx.restore();
  cx.beginPath(); cx.moveTo(390, 200); cx.lineTo(360, 188); cx.lineTo(360, 212); cx.fillStyle = '#111'; cx.fill(); // pointer at right (angle 0)
}
function pick() { // honest weighted random
  const total = prizes.reduce((s, p) => s + p.weight, 0); let r = Math.random() * total;
  return prizes.findIndex(p => (r -= p.weight) < 0);
}
document.getElementById('spin').onclick = e => {
  if (localStorage.getItem('spun')) return result('You already spun today — come back tomorrow!');
  e.target.disabled = true; const i = pick();
  const target = 8 * Math.PI * 2 - (i * seg + seg / 2) - (rot % (Math.PI * 2));
  const o = { r: rot };
  gsap.to(o, { r: rot + target, duration: 4.5, ease: 'power4.out', onUpdate: () => { rot = o.r; draw(); },
    onComplete: () => { localStorage.setItem('spun', Date.now()); result(`You won: ${prizes[i].label}!`); } });
};
const result = t => document.getElementById('wheel-result').textContent = t;
draw();
```

## 2. Scratch card

```html
<div class="scratch" style="position:relative;width:320px;height:180px">
  <div class="prize">CODE: HELLO10</div>
  <canvas id="scratch" width="320" height="180" style="position:absolute;inset:0;touch-action:none"></canvas>
</div>
<button id="reveal">Reveal without scratching</button>
```
```js
const sc = document.getElementById('scratch'), s = sc.getContext('2d');
s.fillStyle = '#b8b8b8'; s.fillRect(0, 0, 320, 180);
s.fillStyle = '#666'; s.font = '20px system-ui'; s.fillText('Scratch here ✦', 90, 95);
s.globalCompositeOperation = 'destination-out'; let down = false;
const scratch = e => { const r = sc.getBoundingClientRect();
  s.beginPath(); s.arc(e.clientX - r.left, e.clientY - r.top, 22, 0, Math.PI * 2); s.fill(); check(); };
sc.addEventListener('pointerdown', e => { down = true; scratch(e); });
addEventListener('pointerup', () => down = false);
sc.addEventListener('pointermove', e => down && scratch(e));
function check() { const d = s.getImageData(0, 0, 320, 180).data; let clear = 0;
  for (let i = 3; i < d.length; i += 16) if (!d[i]) clear++;
  if (clear / (d.length / 16) > 0.55) done(); }
function done() { sc.style.transition = 'opacity .5s'; sc.style.opacity = 0; sc.style.pointerEvents = 'none'; }
document.getElementById('reveal').onclick = done; // keyboard/accessibility path
```

## 3. Quiz / product finder

```js
const quiz = [
  { q: 'What matters most?', a: [['Speed', 'pro'], ['Price', 'lite'], ['Style', 'studio']] },
  { q: 'Who is it for?', a: [['Just me', 'lite'], ['My team', 'pro'], ['Clients', 'studio']] },
];
const results = { lite: 'Lite — simple and affordable', pro: 'Pro — built for speed', studio: 'Studio — make it beautiful' };
let step = 0, score = {};
function render(root) {
  if (step === quiz.length) {
    const best = Object.entries(score).sort((a, b) => b[1] - a[1])[0][0];
    root.innerHTML = `<h3>Your match: ${results[best]}</h3><a class="btn" href="#buy-${best}">See it</a>`; return;
  }
  const { q, a } = quiz[step];
  root.innerHTML = `<p>${step + 1}/${quiz.length}</p><h3>${q}</h3>` +
    a.map(([t, k]) => `<button data-k="${k}">${t}</button>`).join('');
  root.querySelectorAll('button').forEach(b => b.onclick = () => {
    score[b.dataset.k] = (score[b.dataset.k] || 0) + 1; step++;
    gsap.fromTo(root, { opacity: 0, x: 30 }, { opacity: 1, x: 0, duration: .4 }); render(root); });
  root.querySelector('button').focus();
}
render(document.getElementById('quiz'));
```

## 4. Before/after drag compare

```html
<div class="compare" style="--pos:50%">
  <img src="after.jpg" alt="After"><img class="before" src="before.jpg" alt="Before">
  <input type="range" min="0" max="100" value="50" aria-label="Compare before and after"
    oninput="this.parentNode.style.setProperty('--pos', this.value + '%')">
</div>
```
```css
.compare { position:relative; aspect-ratio:16/9; overflow:hidden; }
.compare img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }
.compare .before { clip-path: inset(0 calc(100% - var(--pos)) 0 0); }
.compare input { position:absolute; inset:0; width:100%; height:100%; opacity:0; cursor:ew-resize; }
.compare::after { content:''; position:absolute; top:0; bottom:0; left:var(--pos); width:3px; background:#fff; pointer-events:none; }
```
(A range input gives keyboard + touch for free.)

## 5. Memory match

```js
const icons = ['🍋','🍒','🍇','🍉','🥝','🍑'];
const deck = [...icons, ...icons].sort(() => Math.random() - .5);
const grid = document.getElementById('memory'); let open = [], found = 0, moves = 0;
grid.innerHTML = deck.map((c, i) => `<button class="card" data-c="${c}" aria-label="Card ${i + 1}"><span>${c}</span></button>`).join('');
grid.querySelectorAll('.card').forEach(b => b.onclick = () => {
  if (open.length === 2 || b.classList.contains('flip')) return;
  b.classList.add('flip'); b.setAttribute('aria-label', b.dataset.c); open.push(b);
  if (open.length === 2) { moves++;
    const [x, y] = open;
    if (x.dataset.c === y.dataset.c) { open = []; if (++found === icons.length) win(moves); }
    else setTimeout(() => { open.forEach(o => { o.classList.remove('flip'); o.setAttribute('aria-label', 'Hidden card'); }); open = []; }, 800);
  }
});
```
```css
.card { perspective: 600px; } .card span { display:block; transform: rotateY(90deg); transition: transform .3s; }
.card.flip span { transform: none; }
```

## 6. Catch-the-thing mini arcade (canvas)

Pattern: `requestAnimationFrame` loop, player follows pointer **and** arrow keys, items fall, 30-second timer, score → reward tier. Pause when tab hidden (`document.hidden`) or section scrolled away. Provide a visible Start button; never autoplay sound.

```js
function arcade(cv) {
  const g = cv.getContext('2d'), W = cv.width, H = cv.height;
  let px = W / 2, items = [], score = 0, t = 30, last = 0, run = false, keys = {};
  cv.addEventListener('pointermove', e => px = (e.offsetX / cv.clientWidth) * W);
  addEventListener('keydown', e => keys[e.key] = true); addEventListener('keyup', e => keys[e.key] = false);
  function loop(ts) {
    if (!run) return; const dt = Math.min((ts - (last || ts)) / 1000, .05); last = ts; t -= dt;
    if (keys.ArrowLeft) px -= 400 * dt; if (keys.ArrowRight) px += 400 * dt;
    if (Math.random() < dt * 2) items.push({ x: Math.random() * W, y: -10 });
    items.forEach(i => i.y += 220 * dt);
    items = items.filter(i => { if (i.y > H - 30 && Math.abs(i.x - px) < 40) { score++; return false; } return i.y < H; });
    g.clearRect(0, 0, W, H); g.fillStyle = '#ffd23f'; items.forEach(i => g.fillRect(i.x - 8, i.y - 8, 16, 16));
    g.fillStyle = '#111'; g.fillRect(px - 40, H - 20, 80, 12);
    g.fillText(`Score ${score}  ·  ${Math.ceil(t)}s`, 10, 20);
    if (t <= 0) { run = false; return onEnd(score); } requestAnimationFrame(loop);
  }
  return { start() { score = 0; t = 30; items = []; last = 0; run = true; requestAnimationFrame(loop); }, stop() { run = false; } };
}
```

## 7. Interactive hero playground

Particles that drift and scatter from the cursor (canvas, ~150 points, `devicePixelRatio`-aware, paused when off screen). Keep it decorative: `aria-hidden="true"`, and skip entirely on reduced motion.
