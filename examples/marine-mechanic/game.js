/* Home page: motion (GSAP + Lenis, from vendor/), the service-tag stamp, and "Start it yourself".
   Game: 1) find the fault by testing parts on the outboard photo, 2) clean the salt off the cowling
   (ServiceGame erase, real dirt texture from img/), 3) hold to crank and watch for the tell-tale stream.
   The failed part is random each play. Mouse, touch and keyboard all work; "Skip to the result" works at any time. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  gsap.registerPlugin(ScrollTrigger);

  if (!reduce) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* headline: words rise into place (no split when motion is reduced) */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .07, delay: .1 });
  });

  /* hero photo drifts a little as you scroll (desktop only) */
  ScrollTrigger.matchMedia({
    '(min-width: 921px)': () => {
      if (reduce) return;
      gsap.to('.cover-photo img', { yPercent: 8, ease: 'none', scrollTrigger: { trigger: '.cover', start: 'top top', end: 'bottom top', scrub: true } });
    }
  });

  /* the service tag: the stamp comes down on it when the page opens, and again on request */
  const stamp = document.getElementById('stamp'), again = document.getElementById('stamp-again');
  const stampIt = () => { stamp.classList.remove('go'); void stamp.offsetWidth; stamp.classList.add('go'); };
  if (!reduce) {
    stamp.classList.add('pre');
    const open = () => { stamp.classList.remove('pre'); stampIt(); };
    document.fonts && document.fonts.ready ? document.fonts.ready.then(() => setTimeout(open, 500)) : setTimeout(open, 700);
  } else stamp.classList.add('go');
  again.addEventListener('click', () => { stamp.classList.remove('pre'); stampIt(); });

  /* ===== Start it yourself ===== */
  const fx = document.getElementById('rig'); if (!fx) return;
  const panes = [...fx.querySelectorAll('.pane')], lis = document.querySelectorAll('#steps li');
  const result = document.getElementById('result'), skip = document.getElementById('skip');
  const hint0 = document.getElementById('hint-find'), crankHint = document.getElementById('crank-hint');
  const crankBtn = document.getElementById('crank'), startNow = document.getElementById('start-now');
  const crankFill = document.getElementById('crank-fill'), crankBox = document.getElementById('crankbox');
  const resultPart = document.getElementById('result-part'), again2 = document.getElementById('again');
  const PARTS = {
    plug:     { name: 'spark plug',          bad: 'The tip is black and wet: fouled with carbon. It misfires, so the engine stumbles and will not hold idle.', good: 'Gap and colour look right. The plug is fine.' },
    filter:   { name: 'fuel filter',         bad: 'The bowl is full of rust flakes. Fuel cannot reach the carburetor, so it cranks but will not catch.', good: 'The bowl is clear and the fuel flows. The filter is fine.' },
    impeller: { name: 'water pump impeller', bad: 'No strong stream from the outlet. The rubber vanes are torn and worn, so the engine would overheat.', good: 'A strong stream comes out of the outlet. The pump is fine.' },
    throttle: { name: 'throttle',            bad: '', good: 'The throttle moves freely and returns. Not the problem.' }
  };
  const FAULTS = ['plug', 'filter', 'impeller'];
  const cap = s => s[0].toUpperCase() + s.slice(1);
  let stage = 0, fault, sgApi = null, gameObs = null, skipped = false, holdRaf = 0, holdT0 = 0, cranked = false, playId = 0, locked = false, started = false;

  const setStage = i => {
    stage = i; fx.dataset.stage = i; fx.dataset.progress = i === 3 ? 100 : 0;
    panes.forEach((p, k) => p.classList.toggle('on', k === i));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    result.classList.toggle('on', i === 3); skip.hidden = i >= 3;
    if (i === 1) startClean();
    if (i === 2) { crankFill.style.width = '0%'; crankBox.parentElement.querySelector('.crank-bar').setAttribute('aria-valuenow', '0'); crankBox.classList.remove('running'); crankHint.textContent = 'Hold the button to crank the engine.'; crankBtn.focus({ preventScroll: true }); }
    if (i === 3) { resultPart.textContent = PARTS[fault].name; again2.focus({ preventScroll: true }); }
  };

  const reset = () => {
    fault = FAULTS[Math.random() * FAULTS.length | 0];          // a different failed part each play
    fx.querySelectorAll('.part').forEach(b => b.className = 'part');
    hint0.textContent = 'It will not start. Tap the parts to test them and find the one that failed.';
    cranked = false; locked = false; started = false; crankBox.classList.remove('running');
    playId++;
    if (sgApi && sgApi.destroy) sgApi.destroy();
    sgApi = null; if (gameObs) { gameObs.disconnect(); gameObs = null; }
    document.getElementById('service-game').innerHTML = '';
    setStage(0);
  };

  /* stage 0: find the fault by tapping parts */
  fx.querySelectorAll('.part').forEach(b => b.addEventListener('click', () => {
    if (stage !== 0 || locked) return;
    const k = b.dataset.part, p = PARTS[k];
    if (k === fault) { locked = true; b.className = 'part bad'; hint0.textContent = `Found it. ${cap(p.name)}: ${p.bad}`; fx.dataset.progress = 100;
      setTimeout(() => stage === 0 && setStage(1), 2000); }
    else if (k === 'throttle') { b.className = 'part ok'; hint0.textContent = `Throttle: ${p.good}`; }
    else { b.className = 'part ok'; hint0.textContent = `${cap(p.name)}: ${p.good}`; }
  }));

  /* stage 1: clean the salt off the cowling. ServiceGame erase, real dirt texture from img/. */
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const assets = Promise.all(['img/outboard.jpg', 'img/outboard-mask.png', 'img/mud.webp'].map(load));
  function startClean() {
    if (started || skipped) return;
    started = true; const myPlay = playId;
    assets.then(([photo, mask, mud]) => {
      if (skipped || stage !== 1 || myPlay !== playId) return;
      sgApi = ServiceGame({ root: document.getElementById('service-game'), label: 'Outboard cowling: drag across the salt crust to clean it', W: 800, H: 600, reduce,
        drawBase: photoBase(photo), drawMask: imageMask(mask),
        stages: [{ name: 'Clean the salt', icon: '', hint: 'Rinse the salt crust off the cowling: drag across the motor.', mode: 'erase', radius: 34, goal: .85, strength: .5, rinse: true,
          fill: mudFill(mud) }],
        doneText: 'Salt rinsed off. The cowl is clean.',
        onDone: () => setTimeout(() => stage === 1 && setStage(2), 900) });
      const st = fx.querySelector('.sg-stage');
      if (st) { gameObs = new MutationObserver(() => fx.dataset.progress = st.dataset.progress || 0); gameObs.observe(st, { attributes: true }); }
      ScrollTrigger.refresh();
    }).catch(e => { console.error(e); document.getElementById('service-game').innerHTML = '<p class="hint">The cleaning step could not load. Use "Skip to the result" below.</p>'; });
  }

  /* stage 2: hold to crank. The tell-tale stream runs once it catches. */
  const crankTick = t => {
    const p = Math.min(1, (t - holdT0) / 1400);
    crankFill.style.width = Math.round(p * 100) + '%'; fx.dataset.progress = Math.round(p * 100);
    if (p >= 1) { holdRaf = 0; finishCrank(); return; }
    holdRaf = requestAnimationFrame(crankTick);
  };
  const beginHold = () => { if (stage !== 2 || cranked || holdRaf) return; holdT0 = performance.now(); crankHint.textContent = 'Cranking...'; holdRaf = requestAnimationFrame(crankTick); };
  const endHold = () => { if (holdRaf) { cancelAnimationFrame(holdRaf); holdRaf = 0; } if (!cranked && stage === 2) { crankFill.style.width = '0%'; fx.dataset.progress = 0; crankHint.textContent = 'Let go too soon. Hold the button until it catches.'; } };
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
  again2.addEventListener('click', () => { skipped = false; reset(); });
  reset();
  addEventListener('load', () => ScrollTrigger.refresh());
})();
