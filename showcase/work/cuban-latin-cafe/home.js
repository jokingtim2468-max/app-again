/* Home page motion (GSAP + Lenis, bundled in vendor/) and the window game: pour the cafecito, take the order. */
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

  /* pinned steps with photos (desktop), stacked steps (phone) */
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

  /* ===== the window game: 1) pour the cafecito to the line  2) take the order ===== */
  const fix = document.getElementById('fix'); if (!fix) return;
  const panes = fix.querySelectorAll('.fx-pane'), lis = document.querySelectorAll('.fx-steps li');
  const done = fix.querySelector('.fx-done'), skip = fix.querySelector('.fx-skip');
  const pour = document.getElementById('pour'), cvs = document.getElementById('pour-fx'), cx = cvs.getContext('2d');
  const hint0 = fix.querySelector('[data-pane="0"] .fx-hint'), hint1 = fix.querySelector('[data-pane="1"] .fx-hint');
  const tray = document.getElementById('tray'), tkLines = document.getElementById('tk-lines'), tkNo = document.getElementById('tk-no'), ticket = fix.querySelector('.order-ticket');
  const ITEMS = [
    { id: 'pollo', name: 'Pastelito de pollo', img: 'img/pastelito-pollo.png' },
    { id: 'plain', name: 'Pastelito', img: 'img/pastelito.png' }
  ];
  const H0 = { hint0: 'Hold the cup (or hold Space or Enter) to pour. Let go when the liquid reaches the line.', hint1: 'Drag each pastry onto the ticket, or select it to add it.' };
  /* interior of the cup in the 800 x 600 photo space: rim at top, base at bottom */
  const RIM = 165, BASE = 340, XL0 = 240, XL1 = 285, XR0 = 505, XR1 = 460;
  const xAt = (y, a, b) => a + (b - a) * (y - RIM) / (BASE - RIM);
  const rnd = n => Math.random() * n | 0;
  const shuffle = a => { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = rnd(i + 1); [a[i], a[j]] = [a[j], a[i]]; } return a; };

  let stage = 0, target = .7, p = 0, holding = false, raf = 0, last = 0, poured = false, placed = new Set(), drag = null, autoRaf = 0;

  /* cup: coffee fills from the base up; the dashed line is where to stop */
  const draw = () => {
    cx.clearRect(0, 0, 800, 600);
    const lineY = BASE - target * (BASE - RIM);
    cx.setLineDash([10, 8]); cx.strokeStyle = 'rgba(249,214,92,.95)'; cx.lineWidth = 3;
    cx.beginPath(); cx.moveTo(250, lineY); cx.lineTo(500, lineY); cx.stroke(); cx.setLineDash([]);
    cx.fillStyle = 'rgba(249,214,92,.95)'; cx.font = '700 22px Barlow Condensed, Arial Narrow, sans-serif';
    cx.fillText("LINE", 514, lineY + 8);
    if (p <= 0) return;
    const y = BASE - p * (BASE - RIM), f = y;
    const g = cx.createLinearGradient(0, y, 0, BASE); g.addColorStop(0, '#8a4a1e'); g.addColorStop(1, '#2e1408');
    cx.fillStyle = g; cx.beginPath();
    cx.moveTo(xAt(f, XL0, XL1), f); cx.lineTo(xAt(f, XR0, XR1), f); cx.lineTo(XR1, BASE); cx.lineTo(XL1, BASE); cx.closePath(); cx.fill();
    cx.fillStyle = 'rgba(214,150,70,.85)'; cx.fillRect(xAt(f, XL0, XL1) + 2, f, xAt(f, XR0, XR1) - xAt(f, XL0, XL1) - 4, 7);
  };
  const progress = () => fix.dataset.progress = Math.round(Math.min(p, target) / target * 50);

  const setStage = i => {
    stage = i; fix.dataset.stage = i; fix.dataset.progress = i === 0 ? progress() : i === 1 ? 50 + placed.size * 25 : 100;
    panes.forEach((pn, k) => pn.classList.toggle('on', k === i));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    done.hidden = i < 2; skip.hidden = i >= 2;
    if (i === 1) startOrder();
    if (i === 2) { done.querySelector('a').focus({ preventScroll: true }); if (!reduce) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' }); }
  };

  /* ---- step 1: pour ---- */
  const tick = now => {
    if (!holding) return;
    const dt = Math.min(.1, (now - last) / 1000); last = now;
    p = Math.min(1, p + dt * .42); draw(); progress();
    if (p >= 1 || p >= target + .12) { spill(); return; }
    raf = requestAnimationFrame(tick);
  };
  const startHold = () => {
    if (stage !== 0 || holding || poured || autoRaf) return;
    holding = true; last = performance.now(); raf = requestAnimationFrame(tick);
    hint0.textContent = 'Pouring. Let go when the liquid is on the line.';
  };
  const endHold = () => {
    if (!holding) return;
    holding = false; cancelAnimationFrame(raf);
    if (stage !== 0 || poured) return;
    if (Math.abs(p - target) <= .05) return succeed();
    hint0.textContent = p < target ? 'Not there yet. Hold to pour more.' : 'Missed the line. Starting the cup again.';
    if (p >= target) { p = 0; draw(); progress(); }
  };
  const spill = () => {
    holding = false; cancelAnimationFrame(raf);
    hint0.textContent = 'Too full. It spilled over the rim. Starting the cup again.';
    setTimeout(() => { if (stage !== 0 || poured) return; p = 0; draw(); progress(); }, 900);
  };
  const succeed = () => {
    poured = true; progress();
    hint0.textContent = 'Poured to the line. Now take the order.';
    setTimeout(() => stage === 0 && setStage(1), 900);
  };
  const autoPour = () => {
    if (stage !== 0 || poured || holding || autoRaf) return;
    const from = p, t0 = performance.now(), dur = reduce ? 0 : 1100;
    const step = now => {
      const k = dur ? Math.min(1, (now - t0) / dur) : 1;
      p = from + (target - from) * k; draw(); progress();
      if (k < 1) autoRaf = requestAnimationFrame(step); else { autoRaf = 0; succeed(); }
    };
    autoRaf = requestAnimationFrame(step);
  };
  pour.addEventListener('pointerdown', e => { e.preventDefault(); pour.setPointerCapture(e.pointerId); startHold(); });
  pour.addEventListener('pointerup', endHold);
  pour.addEventListener('pointercancel', endHold);
  pour.addEventListener('keydown', e => { if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) { e.preventDefault(); startHold(); } });
  pour.addEventListener('keyup', e => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); endHold(); } });
  document.getElementById('pour-auto').addEventListener('click', autoPour);

  /* ---- step 2: order ---- */
  const addItem = id => {
    if (placed.has(id) || stage !== 1) return;
    placed.add(id);
    const li = tkLines.querySelector(`[data-line="${id}"]`); if (li) { li.classList.add('ok'); li.querySelector('b').textContent = 'on ticket'; }
    const b = tray.querySelector(`[data-item="${id}"]`); if (b) { b.disabled = true; b.classList.add('used'); b.style.transform = ''; }
    hint1.textContent = placed.size < ITEMS.length ? 'Added. Now the other pastry.' : 'Order complete. Ticket is printed.';
    fix.dataset.progress = 50 + placed.size * 25;
    if (placed.size === ITEMS.length) setTimeout(() => stage === 1 && setStage(2), 700);
  };
  function startOrder() {
    placed.clear();
    tkNo.textContent = String(100 + rnd(900));
    tkLines.innerHTML = shuffle(ITEMS).map(it => `<li data-line="${it.id}"><span>1 x ${it.name}</span><b>waiting</b></li>`).join('');
    tray.innerHTML = shuffle(ITEMS).map(it => `<button type="button" class="tray-item" data-item="${it.id}" aria-label="Add ${it.name} to the ticket"><img src="${it.img}" alt="" draggable="false"><span>${it.name}</span></button>`).join('');
    hint1.textContent = H0.hint1;
  }
  tray.addEventListener('pointerdown', e => {
    const b = e.target.closest('.tray-item'); if (!b || b.disabled) return;
    b.setPointerCapture(e.pointerId); drag = { b, x: e.clientX, y: e.clientY, moved: false, id: b.dataset.item }; b.classList.add('dragging');
  });
  tray.addEventListener('pointermove', e => {
    if (!drag) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (Math.hypot(dx, dy) > 6) drag.moved = true;
    drag.b.style.transform = `translate(${dx}px, ${dy}px)`;
  });
  const endDrag = e => {
    if (!drag) return;
    const { b, moved, id } = drag; drag = null; b.classList.remove('dragging');
    const r = ticket.getBoundingClientRect();
    const over = e.clientX > r.left && e.clientX < r.right && e.clientY > r.top && e.clientY < r.bottom;
    if (!moved || over) addItem(id); else b.style.transform = '';
  };
  tray.addEventListener('pointerup', endDrag);
  tray.addEventListener('pointercancel', () => { if (drag) { drag.b.style.transform = ''; drag.b.classList.remove('dragging'); drag = null; } });
  tray.addEventListener('click', e => { const b = e.target.closest('.tray-item'); if (b && !drag) addItem(b.dataset.item); });
  document.getElementById('order-auto').addEventListener('click', () => { if (stage === 1) ITEMS.forEach(it => addItem(it.id)); });

  /* ---- controls ---- */
  skip.addEventListener('click', () => { p = target; poured = true; placed = new Set(ITEMS.map(i => i.id)); setStage(2); });
  document.getElementById('again').addEventListener('click', reset);
  function reset() {
    target = .55 + Math.random() * .25;          // a different line each play
    p = 0; poured = false; holding = false; cancelAnimationFrame(raf); cancelAnimationFrame(autoRaf); autoRaf = 0;
    hint0.textContent = H0.hint0; draw();
    setStage(0);
  }
  reset();
  addEventListener('load', () => ScrollTrigger.refresh());
})();
