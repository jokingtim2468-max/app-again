/* Home page motion (GSAP + Lenis, bundled in vendor/) and the "Fix the AC" game. */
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

  /* counters */
  document.querySelectorAll('[data-count]').forEach(el => {
    const o = { v: 0 }, pre = el.dataset.pre || '';
    el.textContent = pre + el.dataset.count;
    gsap.fromTo(o, { v: 0 }, { v: +el.dataset.count, duration: reduce ? 0 : 1.6, ease: 'power2.out',
      scrollTrigger: { trigger: el, start: 'top 90%', once: true }, onUpdate: () => el.textContent = pre + Math.round(o.v) });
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

  /* ===== Check the engine bay: find the fault -> clean the part -> start it up ===== */
  const fix = document.getElementById('fix'); if (!fix) return;
  const panes = fix.querySelectorAll('.fx-pane'), lis = document.querySelectorAll('.fx-steps li');
  const done = fix.querySelector('.fx-done'), skip = fix.querySelector('.fx-skip');
  const hint0 = fix.querySelector('[data-pane="0"] .fx-hint');
  /* the three spots are the same on every play; which one is faulty is random */
  const SPOTS = {
    battery: { name: 'Battery terminals', symptom: 'The car clicks when you turn the key and nothing else happens.',
      bad: 'Crust on the terminals. The clamp has no good contact, so the starter gets too little current.',
      good: 'Terminals are tight and clean. Battery voltage reads normal.',
      cx: 500, cy: 360, rx: 64, ry: 48, clean: 'Scrub the crust off the terminal: drag across the clamp.', cleanName: 'Clean the terminal',
      after: 'Running. Terminals clean and 12.6 V at idle.' },
    coolant: { name: 'Coolant reservoir cap', symptom: 'The temperature needle climbs in traffic.',
      bad: 'The cap is caked with dried coolant residue and does not seal. The system loses pressure and runs hot.',
      good: 'The cap seals and the coolant sits between the marks.',
      cx: 370, cy: 347, rx: 44, ry: 42, clean: 'Wipe the crust off the cap: drag across it.', cleanName: 'Clean the cap',
      after: 'Running. Cap sealed and the needle is steady.' },
    airbox: { name: 'Air filter box', symptom: 'The engine idles rough and the check-engine light is on.',
      bad: 'The air box lid is packed with grime, so the engine is starved for air.',
      good: 'The lid is clean and the filter looks fine.',
      cx: 489, cy: 277, rx: 62, ry: 38, clean: 'Clear the grime off the lid: drag across it.', cleanName: 'Clean the air box',
      after: 'Running. Smooth idle and the light is off.' }
  };
  const SPOT_KEYS = Object.keys(SPOTS);
  const hotBtns = [...fix.querySelectorAll('.hot')];
  const volts = document.getElementById('volts'), meter = fix.querySelector('.meter'), meterFill = meter.querySelector('i'), crankHint = document.getElementById('crank-hint');
  const crank = document.getElementById('crank'), crankAuto = document.getElementById('crank-auto');
  const hintCrank = { idle: 'Hold the button until the engine catches.', done: 'Caught. Let it settle.' };
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const imgs = Promise.all(['img/engine.jpg', 'img/mud.webp'].map(load)).then(([e, mu]) => { engineImg = e; mudImg = mu; });
  let stage = 0, fault = 'battery', engineImg, mudImg, found = false, gameOn = false;
  let crankP = 0, holding = false, crankRaf = 0, crankLast = 0, crankAutoOn = false;

  const setStage = i => {
    stage = i; fix.dataset.stage = i; fix.dataset.progress = 0;
    panes.forEach((p, k) => p.classList.toggle('on', k === i));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    done.hidden = i < 3; skip.hidden = i >= 3;
    stopCrank();
    if (i === 1) startClean();
    if (i === 2) resetCrank();
    if (i === 3) { document.getElementById('tdone').textContent = SPOTS[fault].after; document.getElementById('tline').textContent = "That's the visit. Want it done for real today?";
      if (!reduce) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' }); done.querySelector('.btn').focus({ preventScroll: true }); }
  };

  /* step 1: tap the spots. The faulty one is random each play */
  const reset = () => {
    fault = SPOT_KEYS[Math.random() * SPOT_KEYS.length | 0];
    found = false; gameOn = false;
    document.getElementById('service-game').innerHTML = '';
    hotBtns.forEach(b => b.className = 'hot');
    hint0.textContent = 'Symptom: ' + SPOTS[fault].symptom + ' Tap each marked spot to check it.';
    setStage(0);
  };
  hotBtns.forEach(b => b.addEventListener('click', () => {
    if (stage !== 0 || found) return;
    const k = b.dataset.spot, s = SPOTS[k];
    if (k === fault) { found = true; b.className = 'hot bad'; hint0.textContent = `Found it. ${s.name}: ${s.bad}`; fix.dataset.progress = 100;
      setTimeout(() => stage === 0 && setStage(1), 2200); }
    else { b.className = 'hot ok'; hint0.textContent = `${s.name}: ${s.good}`; }
  }));

  /* step 2: clean the faulty part. Mud sits only on that part's real spot in the photo */
  function startClean() {
    const root = document.getElementById('service-game'); root.innerHTML = ''; gameOn = true;
    const s = SPOTS[fault];
    imgs.then(() => {
      if (stage !== 1) return;
      ServiceGame({ root, label: s.cleanName + ': drag across the grime', W: 800, H: 600, reduce,
        drawBase: photoBase(engineImg), drawMask: ellipseMask(s.cx, s.cy, s.rx, s.ry),
        stages: [{ name: s.cleanName, icon: '🧽', hint: s.clean, mode: 'erase', radius: 30, goal: .85, strength: .6, rinse: true, fill: patchFill() }],
        doneText: 'Clean. Nothing blocks the part now.',
        onDone: () => setTimeout(() => stage === 1 && setStage(2), 900) });
      const st = root.querySelector('.sg-stage');
      if (st) new MutationObserver(() => fix.dataset.progress = st.dataset.progress || 0).observe(st, { attributes: true });
      ScrollTrigger.refresh();
    }).catch(e => { console.error(e); root.innerHTML = '<p>The clean step could not load. Use "Skip to the result" below.</p>'; });
  }
  function ellipseMask(cx, cy, rx, ry) { return c => { c.fillStyle = '#000'; c.beginPath(); c.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2); c.fill(); }; }
  /* real mud photo, random rotation and offset each play, uneven darker build-up on top */
  function patchFill() { return (c, W, H, m) => {
    const pat = c.createPattern(mudImg, 'repeat'), a = Math.random() * 6.283;
    pat.setTransform(new DOMMatrix().rotate(a * 57.3).translate(Math.random() * 400, Math.random() * 400));
    c.fillStyle = pat; c.globalAlpha = .92; c.fillRect(0, 0, W, H); c.globalAlpha = 1;
    for (let i = 0; i < 14; i++) { const x = Math.random() * W, y = Math.random() * H, r = 10 + Math.random() * 26;
      const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, 'rgba(20,14,8,.5)'); g.addColorStop(1, 'rgba(20,14,8,0)'); c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2); }
    c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over';
  }; }

  /* step 3: hold to crank. Hold, release, or use the button for keyboard and switch users */
  const VMIN = 11.8, VMAX = 12.6;
  function resetCrank() { crankP = 0; crankAutoOn = false; crankHint.textContent = hintCrank.idle; paintCrank(); }
  function paintCrank() { meterFill.style.transform = `scaleX(${crankP / 100})`; meter.setAttribute('aria-valuenow', Math.round(crankP));
    volts.textContent = (VMIN + (VMAX - VMIN) * crankP / 100).toFixed(1); fix.dataset.progress = Math.round(crankP); }
  function stopCrank() { holding = false; crankAutoOn = false; cancelAnimationFrame(crankRaf); crankRaf = 0; }
  function crankFrame(t) {
    const dt = Math.min(64, t - crankLast); crankLast = t;
    if (holding || crankAutoOn) crankP = Math.min(100, crankP + dt / (crankAutoOn ? 1200 : 1800) * 100);
    else crankP = Math.max(0, crankP - dt / 1000 * 45);
    paintCrank();
    if (crankP >= 100) { stopCrank(); crankHint.textContent = hintCrank.done; setTimeout(() => stage === 2 && setStage(3), reduce ? 200 : 700); return; }
    if (holding || crankAutoOn || crankP > 0) crankRaf = requestAnimationFrame(crankFrame);
    else crankRaf = 0;
  }
  function startHold() { if (stage !== 2) return; holding = true; crankLast = performance.now(); if (!crankRaf) crankRaf = requestAnimationFrame(crankFrame); }
  function endHold() { holding = false; if (stage === 2 && !crankRaf && crankP > 0) { crankLast = performance.now(); crankRaf = requestAnimationFrame(crankFrame); } }
  crank.addEventListener('pointerdown', e => { e.preventDefault(); startHold(); });
  ['pointerup', 'pointerleave', 'pointercancel'].forEach(ev => crank.addEventListener(ev, endHold));
  crank.addEventListener('keydown', e => { if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) { e.preventDefault(); startHold(); } });
  crank.addEventListener('keyup', e => { if (e.key === ' ' || e.key === 'Enter') endHold(); });
  crankAuto.addEventListener('click', () => { if (stage !== 2) return; crankAutoOn = true; crankLast = performance.now(); if (!crankRaf) crankRaf = requestAnimationFrame(crankFrame); });

  /* Skip works at any time, even before the photos load */
  skip.addEventListener('click', () => setStage(3));
  document.getElementById('again').addEventListener('click', reset);
  reset();
  addEventListener('load', () => ScrollTrigger.refresh());
})();
