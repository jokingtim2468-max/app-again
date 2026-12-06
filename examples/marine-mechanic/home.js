/* Home page motion (GSAP + Lenis, bundled in vendor/) and the "Start it yourself" game.
   Game: 1) find the fault by testing parts on the outboard photo, 2) clean the salt off the cowling (ServiceGame erase),
   3) crank it and watch for the tell-tale water stream. The fault is random each play. */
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

  /* counters: real counts of things the page describes, no invented statistics */
  document.querySelectorAll('[data-count]').forEach(el => {
    const o = { v: 0 };
    el.textContent = el.dataset.count;
    gsap.fromTo(o, { v: 0 }, { v: +el.dataset.count, duration: reduce ? 0 : 1.2, ease: 'power2.out',
      scrollTrigger: { trigger: el, start: 'top 90%', once: true }, onUpdate: () => el.textContent = Math.round(o.v) });
  });

  const pin = document.querySelector('.pin'), steps = gsap.utils.toArray('.pin .pstep'), photos = gsap.utils.toArray('.pin-photos img');
  const showPhoto = i => photos.forEach((p, k) => p.classList.toggle('on', k === i % photos.length));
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

  /* ===== Start it yourself ===== */
  const fx = document.getElementById('mm'); if (!fx) return;
  const panes = fx.querySelectorAll('.fx-pane'), lis = document.querySelectorAll('.fx-steps li');
  const done = fx.querySelector('.fx-done'), skip = fx.querySelector('.fx-skip');
  const hint0 = fx.querySelector('[data-pane="0"] .fx-hint');
  const crankHint = document.getElementById('crank-hint'), crankBtn = document.getElementById('crank'), startNow = document.getElementById('start-now');
  const crankBar = fx.querySelector('.crank-bar span'), crankBox = fx.querySelector('.crankbox');
  const PARTS = {
    plug:     { name: 'spark plug',          bad: 'The tip is black and wet: fouled with carbon. It misfires, so the engine stumbles and will not hold idle.', good: 'Gap and colour look right. The plug is fine.' },
    filter:   { name: 'fuel filter',         bad: 'The bowl is full of rust flakes. Fuel cannot reach the carburetor, so it cranks but will not catch.', good: 'The bowl is clear and the fuel flows. The filter is fine.' },
    impeller: { name: 'water pump impeller', bad: 'No strong stream from the outlet. The rubber vanes are torn and worn, so the engine would overheat.', good: 'A strong stream comes out of the outlet. The pump is fine.' },
    throttle: { name: 'throttle',            bad: '', good: 'The throttle moves freely and returns. Not the problem.' }
  };
  const FAULTS = ['plug', 'filter', 'impeller'];
  let stage = 0, fault, game = null, gameObs = null, sgApi = null, skipped = false, holdRaf = 0, holdT0 = 0, cranked = false, playId = 0, locked = false;

  const setStage = i => {
    stage = i; fx.dataset.stage = i; fx.dataset.progress = i === 3 ? 100 : 0;
    panes.forEach((p, k) => p.classList.toggle('on', k === i));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    done.hidden = i < 3; skip.hidden = i >= 3;
    if (i === 1) startClean();
    if (i === 2) { crankBar.style.width = '0%'; crankHint.textContent = 'Hold the button to crank the engine.'; crankBtn.focus({ preventScroll: true }); }
    if (i === 3) {
      document.getElementById('mm-part').textContent = PARTS[fault].name;
      if (!reduce) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' });
      done.querySelector('.btn').focus({ preventScroll: true });
    }
  };

  const reset = () => {
    fault = FAULTS[Math.random() * FAULTS.length | 0];          // a different failed part each play
    fx.querySelectorAll('.part').forEach(b => b.className = 'part');
    hint0.textContent = "It won't start. Tap the parts to test them and find the one that failed.";
    cranked = false; locked = false; crankBox.classList.remove('running');
    playId++;
    if (sgApi && sgApi.destroy) sgApi.destroy();
    game = null; sgApi = null; if (gameObs) { gameObs.disconnect(); gameObs = null; }
    document.getElementById('service-game').innerHTML = '';
    setStage(0);
  };

  /* stage 0: find the fault by tapping parts */
  fx.querySelectorAll('.part').forEach(b => b.addEventListener('click', () => {
    if (stage !== 0 || locked) return;
    const k = b.dataset.part, p = PARTS[k];
    if (k === fault) { locked = true; b.className = 'part bad'; hint0.textContent = `Found it. ${p.name[0].toUpperCase() + p.name.slice(1)}: ${p.bad}`; fx.dataset.progress = 100; setTimeout(() => stage === 0 && setStage(1), 2000); }
    else if (k === 'throttle') { b.className = 'part ok'; hint0.textContent = `Throttle: ${p.good}`; }
    else { b.className = 'part ok'; hint0.textContent = `${p.name[0].toUpperCase() + p.name.slice(1)}: ${p.good}`; }
  }));

  /* stage 1: clean the salt off the cowling. ServiceGame erase, real dirt texture from the template's img/. */
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const assets = Promise.all(['img/outboard.jpg', 'img/outboard-mask.png', 'img/mud.webp'].map(load));
  function startClean() {
    if (game || skipped) return;
    game = true; const myPlay = playId;
    assets.then(([photo, mask, mud]) => {
      if (skipped || stage !== 1 || myPlay !== playId) return;
      sgApi = ServiceGame({ root: document.getElementById('service-game'), label: 'Outboard cowling: drag across the salt crust to clean it', W: 800, H: 600, reduce,
        drawBase: photoBase(photo), drawMask: imageMask(mask),
        stages: [{ name: 'Clean the salt', icon: '💧', hint: 'Rinse the salt crust off the cowling: drag across the motor.', mode: 'erase', radius: 34, goal: .85, strength: .5, rinse: true,
          fill: mudFill(mud) }],
        doneText: 'Salt rinsed off. The cowl is clean.',
        onDone: () => setTimeout(() => stage === 1 && setStage(2), 900) });
      const st = fx.querySelector('.sg-stage');
      if (st) { gameObs = new MutationObserver(() => fx.dataset.progress = st.dataset.progress || 0); gameObs.observe(st, { attributes: true }); }
      ScrollTrigger.refresh();
    }).catch(e => { console.error(e); document.getElementById('service-game').innerHTML = '<p>The cleaning step could not load. Use "Skip to the result" below.</p>'; });
  }

  /* stage 2: hold to crank. The tell-tale stream appears once it starts. */
  const crankTick = t => {
    const p = Math.min(1, (t - holdT0) / 1400);
    crankBar.style.width = Math.round(p * 100) + '%'; fx.dataset.progress = Math.round(p * 100);
    if (p >= 1) { holdRaf = 0; finishCrank(); return; }
    holdRaf = requestAnimationFrame(crankTick);
  };
  const beginHold = () => { if (stage !== 2 || cranked || holdRaf) return; holdT0 = performance.now(); crankHint.textContent = 'Cranking...'; holdRaf = requestAnimationFrame(crankTick); };
  const endHold = () => { if (holdRaf) { cancelAnimationFrame(holdRaf); holdRaf = 0; } if (!cranked && stage === 2) { crankBar.style.width = '0%'; fx.dataset.progress = 0; crankHint.textContent = 'Let go too soon. Hold the button until it catches.'; } };
  function finishCrank() {
    if (cranked) return; cranked = true;
    crankHint.textContent = 'It caught. Watch for the tell-tale stream from the outlet.';
    crankBox.classList.add('running'); fx.dataset.progress = 100;
    setTimeout(() => stage === 2 && setStage(3), reduce ? 0 : 1600);
  }
  crankBtn.addEventListener('pointerdown', e => { if (e.button === 0) beginHold(); });
  ['pointerup', 'pointerleave', 'pointercancel'].forEach(ev => crankBtn.addEventListener(ev, endHold));
  crankBtn.addEventListener('keydown', e => { if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) { e.preventDefault(); beginHold(); } });
  crankBtn.addEventListener('keyup', e => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); endHold(); } });
  startNow.addEventListener('click', () => { if (stage === 2) finishCrank(); });

  /* Skip works at any time, even before the cleaning photo has loaded */
  skip.addEventListener('click', () => { skipped = true; if (sgApi && sgApi.destroy) sgApi.destroy(); setStage(3); });
  document.getElementById('again').addEventListener('click', () => { skipped = false; reset(); });
  reset();
  addEventListener('load', () => ScrollTrigger.refresh());
})();
