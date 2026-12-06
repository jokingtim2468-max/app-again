/* Home page motion (GSAP + Lenis, bundled in vendor/) and the "Land the one" game. */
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

  /* counters: only facts about this site (see the footer note) */
  document.querySelectorAll('[data-count]').forEach(el => {
    const o = { v: 0 };
    el.textContent = el.dataset.count;
    gsap.fromTo(o, { v: 0 }, { v: +el.dataset.count, duration: reduce ? 0 : 1.4, ease: 'power2.out',
      scrollTrigger: { trigger: el, start: 'top 90%', once: true }, onUpdate: () => el.textContent = Math.round(o.v) });
  });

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

  /* ===== Land the one: rig the bait -> cast and wait -> fight the fish ===== */
  const fx = document.getElementById('catch'); if (!fx) return;
  const panes = fx.querySelectorAll('.fx-pane'), lis = document.querySelectorAll('.fx-steps li');
  const result = fx.querySelector('.fx-done'), skip = fx.querySelector('.fx-skip');
  const tray = fx.querySelector('.tray'), clue = fx.querySelector('#clue'), hookspot = fx.querySelector('.hookspot');
  const castPad = fx.querySelector('.cast-pad'), fightPad = fx.querySelector('.fight-pad');
  const meterI = castPad.querySelector('.meter i'), meterBand = castPad.querySelector('.meter b'), castHint = castPad.querySelector('.fx-hint');
  const tensionI = fightPad.querySelector('.tension i'), tensionBand = fightPad.querySelector('.tension b'), fightHint = fightPad.querySelector('.fx-hint'), fightBar = fightPad.querySelector('.prog i');

  /* what the day's fish want, and the bait that matches it. Each play picks a new depth */
  const BAITS = {
    mid: { name: 'Paddle-tail', tag: 'swims mid-water', img: 'img/bait-paddle.png', clue: 'Fish are working mid-water, about 15 ft down. Pick the bait that swims.' },
    bottom: { name: 'Gold soft bait', tag: 'sinks to the bottom', img: 'img/bait-gold.png', clue: 'Fish are sitting on the bottom, about 30 ft down. Pick the bait that sinks.' },
    top: { name: 'Jig tail', tag: 'worked on top', img: 'img/bait-jig.png', clue: 'Fish are feeding on top. Pick the bait you can work across the surface.' }
  };
  const KEYS = Object.keys(BAITS);

  let stage = 0, day, cast = null, fight = null, skipped = false, timers = [];
  let castMeter = 0, castHolding = false, castStart = 0, castPeriod = 2, castLo = 40, castHold = 0;
  let tension = 50, tBand = [40, 62], inBand = 0, fishRun = 0, nextRun = 0, holding = false, lastT = 0, raf = 0;
  let log = {};

  const later = (fn, ms) => { const id = setTimeout(fn, ms); timers.push(id); return id; };
  const clearTimers = () => { timers.forEach(clearTimeout); timers = []; };
  const pick = a => a[Math.random() * a.length | 0];

  function setStage(i) {
    stage = i; fx.dataset.stage = i; fx.dataset.progress = i === 3 ? 100 : 0;
    panes.forEach((p, k) => p.classList.toggle('on', k === i));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    skip.hidden = i >= 3;
    result.hidden = i < 3;
    if (i === 1) { castPad.focus({ preventScroll: true }); castHint.textContent = 'Hold Space (or press and hold the pad) and let go when the marker is in the band.'; }
    if (i === 2) { fightPad.focus({ preventScroll: true }); startFight(); }
    if (i === 3) { stopFight(); showLog(); if (!reduce) gsap.from(result, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' }); result.querySelector('h3').focus({ preventScroll: true }); }
  }

  /* ---- step 1: rig the bait ---- */
  function renderTray() {
    tray.innerHTML = '';
    KEYS.sort(() => Math.random() - .5).forEach(k => {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'bait'; b.dataset.key = k;
      b.innerHTML = `<img src="${BAITS[k].img}" alt=""><span>${BAITS[k].name}<small>${BAITS[k].tag}</small></span>`;
      tray.appendChild(b);
    });
  }
  function rigBait(key, from) {
    if (stage !== 0) return;
    const b = tray.querySelector(`[data-key="${key}"]`);
    if (key === day) {
      b.className = 'bait on-hook'; b.disabled = true; hookspot.classList.add('sticks');
      clue.textContent = `It sticks. ${BAITS[key].name} ${BAITS[key].tag}, right for today.`;
      fx.dataset.progress = 100; later(() => stage === 0 && setStage(1), 1300);
    } else {
      b.classList.add('bad');
      clue.textContent = `${BAITS[key].name} ${BAITS[key].tag}. Wrong for today. It falls off the rig. ${BAITS[day].clue}`;
      later(() => b.classList.remove('bad'), 700);
    }
  }
  tray.addEventListener('click', e => { const b = e.target.closest('.bait'); if (!b || b.disabled) return;
    if (b.dataset.dragged) { delete b.dataset.dragged; return; } rigBait(b.dataset.key); });
  /* drag: a bait dropped on the hook is rigged */
  tray.addEventListener('pointerdown', e => {
    const b = e.target.closest('.bait'); if (!b || b.disabled || stage !== 0 || e.pointerType === 'keyboard') return;
    const sx = e.clientX, sy = e.clientY; let moved = false; b.setPointerCapture(e.pointerId);
    const move = ev => { const dx = ev.clientX - sx, dy = ev.clientY - sy; if (!moved && Math.hypot(dx, dy) < 8) return; moved = true;
      b.classList.add('dragging'); b.style.transform = `translate(${dx}px,${dy}px)`; };
    const up = ev => { b.removeEventListener('pointermove', move); b.removeEventListener('pointerup', up); b.removeEventListener('pointercancel', up);
      b.classList.remove('dragging'); b.style.transform = '';
      if (!moved) return;
      b.dataset.dragged = '1';
      const h = hookspot.getBoundingClientRect(), cx = h.left + h.width / 2, cy = h.top + h.height / 2;
      if (Math.hypot(ev.clientX - cx, ev.clientY - cy) < Math.max(70, h.width * 1.6)) rigBait(b.dataset.key, 'drag');
      else clue.textContent = 'Drop it on the hook on the rod.';
    };
    b.addEventListener('pointermove', move); b.addEventListener('pointerup', up); b.addEventListener('pointercancel', up);
  });

  /* ---- step 2: cast and wait ---- */
  const castDown = () => { if (stage !== 1 || castHolding) return; castHolding = true; castStart = performance.now(); castPad.dataset.holding = 1; };
  const castUp = () => { if (stage !== 1 || !castHolding) return; castHolding = false; delete castPad.dataset.holding;
    const v = castMeter; const inside = v >= castLo && v <= castLo + 14;
    const yd = Math.round(60 + v * 3.4);
    if (inside) { cast = yd; castHint.textContent = `Cast about ${yd} yd. Into the bite.`; castPad.dataset.progress = 100; fx.dataset.progress = 100; later(() => stage === 1 && setStage(2), 1100); }
    else { castHint.textContent = v < castLo ? `Short by ${yd} yd. Hold a little longer and let go in the band.` : `Long, over the bite at ${yd} yd. Try again.`; }
  };
  castPad.addEventListener('pointerdown', e => { if (e.target.closest('button')) return; castDown(); });
  addEventListener('pointerup', castUp);
  castPad.addEventListener('keydown', e => { if (e.code === 'Space' || e.key === ' ') { e.preventDefault(); if (!e.repeat) castDown(); } });
  castPad.addEventListener('keyup', e => { if (e.code === 'Space' || e.key === ' ') { e.preventDefault(); castUp(); } });
  fx.querySelector('.cast-auto').addEventListener('click', () => { if (stage !== 1) return; castMeter = castLo + 7; castHolding = true; castUp(); castMeter = castLo + 7; });

  function castFrame(now) {
    if (stage === 1 && castHolding) { const t = (now - castStart) / 1000; castMeter = (1 - Math.cos(Math.PI * 2 * t / castPeriod)) / 2 * 100; }
    meterI.style.transform = `scaleX(${castMeter / 100})`;
    meterBand.style.left = castLo + '%'; meterBand.style.width = '14%';
    castPad.dataset.meter = Math.round(castMeter); castPad.dataset.bandLo = castLo; castPad.dataset.bandHi = castLo + 14;
    requestAnimationFrame(castFrame);
  }
  requestAnimationFrame(castFrame);

  /* ---- step 3: fight the fish ---- */
  const FIGHT_NEED = 6;   /* seconds the line must stay in the band */
  function startFight() {
    tension = 50; inBand = 0; fishRun = 0; nextRun = performance.now() + 1200 + Math.random() * 1500; holding = false;
    tBand = [30 + (Math.random() * 30 | 0), 0]; tBand[1] = tBand[0] + 22;
    tensionBand.style.bottom = tBand[0] + '%'; tensionBand.style.height = '22%';
    fightPad.dataset.bandLo = tBand[0]; fightPad.dataset.bandHi = tBand[1]; fightPad.dataset.progress = 0;
    fightHint.textContent = 'Hold Space to reel. Let go when the line is slack. Keep the marker in the band.';
    lastT = performance.now(); cancelAnimationFrame(raf); raf = requestAnimationFrame(fightFrame);
  }
  function stopFight() { cancelAnimationFrame(raf); holding = false; }
  const fightDown = () => { if (stage === 2) holding = true; };
  const fightUp = () => { holding = false; };
  fightPad.addEventListener('pointerdown', fightDown); addEventListener('pointerup', fightUp);
  fightPad.addEventListener('keydown', e => { if (e.code === 'Space' || e.key === ' ') { e.preventDefault(); fightDown(); } });
  fightPad.addEventListener('keyup', e => { if (e.code === 'Space' || e.key === ' ') { e.preventDefault(); fightUp(); } });
  fx.querySelector('.fight-auto').addEventListener('click', () => { if (stage === 2) { inBand = FIGHT_NEED; } });

  function fightFrame(now) {
    if (stage !== 2) return;
    const dt = Math.min(.1, (now - lastT) / 1000); lastT = now;
    if (now > nextRun) { fishRun = .5; nextRun = now + 1600 + Math.random() * 1600; }   /* the fish makes a run */
    if (fishRun > 0) fishRun -= dt;
    tension += (holding ? 55 : -38) * dt + (fishRun > 0 ? 34 * dt : 0);
    tension = Math.max(0, Math.min(100, tension));
    if (tension >= tBand[0] && tension <= tBand[1]) { inBand += dt; fightHint.textContent = 'In the band. Keep it there.'; }
    else fightHint.textContent = tension < tBand[0] ? 'Slack line. Hold Space to reel in.' : 'Line too tight. Let go a moment.';
    const p = Math.min(1, inBand / FIGHT_NEED);
    fightBar.style.transform = `scaleX(${p})`; fightPad.dataset.progress = Math.round(p * 100); fx.dataset.progress = Math.round(p * 100);
    tensionI.style.transform = `scaleY(${tension / 100})`; fightPad.dataset.tension = Math.round(tension);
    if (fightBar && inBand >= FIGHT_NEED) { fightHint.textContent = 'Landed.'; later(() => stage === 2 && setStage(3), 900); stopFight(); return; }
    raf = requestAnimationFrame(fightFrame);
  }

  /* ---- result ---- */
  function showLog() {
    if (cast == null) cast = 60 + (Math.random() * 40 | 0) * 3.4 | 0;
    const f = Math.round(inBand > 0 ? inBand : FIGHT_NEED);
    fx.querySelector('[data-log=bait]').textContent = BAITS[day].name;
    fx.querySelector('[data-log=cast]').textContent = Math.round(cast) + ' yd';
    fx.querySelector('[data-log=fight]').textContent = f + ' s in the band';
    fx.querySelector('[data-log=day]').textContent = BAITS[day].tag;
    fx.dataset.progress = 100;
  }

  function reset() {
    clearTimers(); stopFight();
    day = pick(KEYS); fx.dataset.day = day; cast = null; castMeter = 0; castHolding = false; delete castPad.dataset.holding; castLo = 22 + (Math.random() * 60 | 0);
    castPeriod = 1.5 + Math.random() * .8;
    castPad.dataset.progress = 0; castHint.textContent = 'Hold Space (or press and hold the pad) and let go when the marker is in the band.';
    renderTray(); hookspot.classList.remove('sticks');
    clue.textContent = BAITS[day].clue;
    fx.querySelector('.fx-pane[data-pane="0"] .fx-hint') && (fx.querySelector('.fx-pane[data-pane="0"] .fx-hint').textContent = 'Pick the bait for today, or drag it onto the hook.');
    setStage(0);
  }

  skip.addEventListener('click', () => { if (stage >= 3) return; skipped = true; cast = null; inBand = FIGHT_NEED; setStage(3); });
  fx.querySelector('.rig-auto').addEventListener('click', () => rigBait(day));
  fx.querySelector('.again').addEventListener('click', reset);

  /* keep the progress counter for the first two steps in sync on any change */
  reset();
  addEventListener('load', () => ScrollTrigger.refresh());
})();
