/* Home page: motion (GSAP + Lenis from vendor/), the sample tide chart, and the "Check the lift" game. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  gsap.registerPlugin(ScrollTrigger);
  if (!reduce) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* headline: split into words so each one rises in */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .06, delay: .15 });
  });

  ScrollTrigger.batch('[data-reveal]', { start: 'top 90%', once: true,
    onEnter: els => gsap.to(els, { opacity: 1, y: 0, duration: reduce ? 0 : .9, ease: 'power3.out', stagger: .08 }) });

  if (matchMedia('(hover:hover)').matches && !reduce) document.querySelectorAll('.btn:not(.hold)').forEach(b => {
    b.addEventListener('mousemove', e => { const r = b.getBoundingClientRect();
      gsap.to(b, { x: (e.clientX - r.left - r.width / 2) * .15, y: (e.clientY - r.top - r.height / 2) * .15, duration: .3 }); });
    b.addEventListener('mouseleave', () => gsap.to(b, { x: 0, y: 0, duration: .5, ease: 'power3.out' }));
  });

  /* ===== hero: the sample tide chart with a bunk marker. Clear once the marker is above the curve. ===== */
  const sheet = document.getElementById('tide-sheet');
  if (sheet) {
    const MAXV = .748, CLEAR = MAXV + .06;          // highest point of the sample curve (0 to 1), plus a margin
    const yOf = v => 360 - v * 320;                 // chart y (viewBox 0 0 1200 400) for a level 0 to 1
    const bunk = document.getElementById('bunk-line'), tag = document.getElementById('bunk-tag');
    const input = document.getElementById('bunk-h'), out = document.getElementById('bunk-out'), read = document.getElementById('bunk-read');
    const curve = document.getElementById('tide-curve'), water = document.getElementById('tide-water');
    let tween = null;
    const setBunk = pct => {
      const v = Math.max(0, Math.min(100, Math.round(pct))) / 100, y = yOf(v);
      bunk.setAttribute('y1', y); bunk.setAttribute('y2', y);
      tag.setAttribute('transform', `translate(1140 ${y})`);
      input.value = Math.round(v * 100); out.textContent = Math.round(v * 100) + '%';
      const clear = v >= CLEAR;
      read.textContent = clear ? 'Clear. The bunks sit above the sample high tide.' : 'Under the water line. Raise the bunks until they clear the curve.';
      sheet.classList.toggle('is-clear', clear);
    };
    setBunk(20);
    input.addEventListener('input', () => { if (tween) tween.kill(); setBunk(+input.value); });
    document.getElementById('bunk-clear').addEventListener('click', () => { if (tween) tween.kill(); setBunk(84); });
    if (!reduce) {
      const len = curve.getTotalLength();
      curve.style.strokeDasharray = len; curve.style.strokeDashoffset = len;
      const draw = gsap.timeline({ scrollTrigger: { trigger: sheet, start: 'top 85%', once: true } });
      draw.to(curve, { strokeDashoffset: 0, duration: 1.6, ease: 'power2.inOut' }, 0)
          .from(water, { opacity: 0, duration: 1.2 }, .3);
      const obj = { v: 20 };
      tween = gsap.to(obj, { v: 84, duration: 1.8, delay: 1.4, ease: 'power2.inOut', onUpdate: () => setBunk(obj.v),
        scrollTrigger: { trigger: sheet, start: 'top 85%', once: true } });
    }
  }

  /* ===== Check the lift: 1) find the worn part, 2) raise the bunks above the tide, 3) run the lift ===== */
  const fx = document.getElementById('lift-game');
  if (fx) {
    const PARTS = {
      motor: { name: 'Motor cover', bad: 'The cover is cracked and salt has got into the housing. The motor is working too hard to start.', good: 'Cover sealed and the housing is dry. Not the motor.' },
      guide: { name: 'Guide post and cable', bad: 'The cable is frayed where it runs through the guide post, so it binds on the way up.', good: 'The cable runs straight through the post with no wear. Not the cable.' },
      bunk:  { name: 'Bunk', bad: 'The bunk crossbar is cracked at a weld, so the hull can shift as the lift rises.', good: 'The crossbar is solid and level. Not the bunk.' }
    };
    const panes = fx.querySelectorAll('.fx-pane'), lis = fx.querySelectorAll('.fx-track li');
    const done = fx.querySelector('.fx-done'), skip = fx.querySelector('.fx-skip'), result = fx.querySelector('.fx-result');
    const hint0 = fx.querySelector('[data-pane="0"] .fx-hint'), hint1 = fx.querySelector('[data-pane="1"] .fx-hint'), hint2 = fx.querySelector('[data-pane="2"] .fx-hint');
    const hotspots = fx.querySelectorAll('.hs');
    const water = document.getElementById('water'), tideLabel = document.getElementById('tide-label');
    const keel = document.getElementById('keel'), keelLabel = document.getElementById('keel-label');
    const slider = document.getElementById('lift-h'), sliderOut = document.getElementById('lift-hout');
    const hold = document.getElementById('hold'), gaugeBar = document.getElementById('gauge-bar'), gaugeOut = document.getElementById('gauge-out');
    const KEEL_START = 92, KEEL_RANGE = .62;             // keel height in % of the stage: 92 at the bottom, rising with the slider
    let stage = 0, fault = 'bunk', tide = 50, lift = 0, holding = false, running = false, last = 0, skipped = false, cleared = false, timers = [];
    const later = (fn, ms) => { timers.push(setTimeout(fn, ms)); };
    const keelY = v => KEEL_START - v * KEEL_RANGE;
    const clearY = () => tide - 6;                      // keel must sit at least 6% above the tide line

    const setStage = i => {
      stage = i; fx.dataset.stage = i; fx.dataset.progress = 0;
      panes.forEach((p, k) => p.classList.toggle('on', k === i));
      lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
      done.hidden = i < 3; skip.hidden = i >= 3;
      if (i === 1) { cleared = false; water.style.top = tide + '%'; tideLabel.style.top = tide + '%'; slider.value = 0; lift = 0; drawKeel(); hint1.textContent = 'The bunks are under the tide line. Raise the lift until the keel clears the water.'; slider.focus({ preventScroll: true }); }
      if (i === 2) { lift = 0; holding = false; drawGauge(); hint2.textContent = 'Hold the button to run the lift. Let go and it drops back.'; startLoop(); }
      if (i === 3) { holding = false; hold.classList.remove('on'); lift = 100; drawGauge();
        if (!reduce) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' });
        result.textContent = skipped ? `Skipped. The worn part this time was: ${PARTS[fault].name.toLowerCase()}.` : `You found the worn part: ${PARTS[fault].name.toLowerCase()}. The bunks cleared the tide and the lift ran to the top.`;
        done.querySelector('.btn').focus({ preventScroll: true }); }
    };
    const reset = () => {
      timers.forEach(clearTimeout); timers = []; skipped = false;
      fault = ['motor', 'guide', 'bunk'][Math.random() * 3 | 0];          // a different worn part each play
      tide = 42 + (Math.random() * 17 | 0);                                // and a different tide line each play
      hotspots.forEach(b => b.className = 'hs');
      hint0.textContent = 'Tap the parts to check them. One of them has worn out.';
      setStage(0);
    };

    /* step 1: tap the parts */
    const found = k => {
      hotspots.forEach(b => { if (b.dataset.part === k) b.className = 'hs bad'; });
      hint0.textContent = `Found it. ${PARTS[k].name}: ${PARTS[k].bad}`;
      fx.dataset.progress = 100;
      later(() => stage === 0 && setStage(1), 2200);
    };
    hotspots.forEach(b => b.addEventListener('click', () => {
      if (stage !== 0) return;
      const k = b.dataset.part;
      if (k === fault) return found(k);
      b.className = 'hs ok';
      hint0.textContent = `${PARTS[k].name}: ${PARTS[k].good}`;
    }));
    document.getElementById('find-auto').addEventListener('click', () => { if (stage === 0) found(fault); });

    /* step 2: the tide line */
    const drawKeel = () => {
      const y = keelY(lift);
      keel.style.top = y + '%'; keelLabel.style.top = y + '%';
      sliderOut.textContent = Math.round(lift) + '%';
      fx.dataset.progress = Math.max(0, Math.min(100, Math.round((KEEL_START - y) / (KEEL_START - clearY()) * 100)));
      return y <= clearY();
    };
    const onLift = () => {
      if (stage !== 1) return;
      lift = +slider.value;
      if (drawKeel()) {
        hint1.textContent = 'Keel clear of the tide. The bunks are dry.';
        if (!cleared) { cleared = true; later(() => stage === 1 && setStage(2), 900); }   // schedule the advance once
      } else hint1.textContent = 'The keel is still under the tide line. Raise the lift.';
    };
    slider.addEventListener('input', onLift);
    document.getElementById('tide-auto').addEventListener('click', () => {
      if (stage !== 1) return;
      slider.value = Math.ceil((KEEL_START - clearY()) / KEEL_RANGE) + 1; onLift();
    });

    /* step 3: hold to run the lift */
    const drawGauge = () => { gaugeBar.style.width = lift + '%'; gaugeOut.textContent = Math.round(lift) + '%'; fx.dataset.progress = Math.round(lift); };
    const frame = now => {
      if (stage !== 2) { running = false; return; }
      const dt = Math.min(64, now - last); last = now;
      lift = holding ? Math.min(100, lift + dt * .036) : Math.max(0, lift - dt * .02);
      drawGauge();
      if (lift >= 100) { holding = false; hold.classList.remove('on'); later(() => stage === 2 && setStage(3), 450); running = false; return; }
      requestAnimationFrame(frame);
    };
    const startLoop = () => { if (!running) { running = true; last = performance.now(); requestAnimationFrame(frame); } };
    const press = () => { if (stage !== 2) return; holding = true; hold.classList.add('on'); startLoop(); };
    const release = () => { holding = false; hold.classList.remove('on'); };
    hold.addEventListener('pointerdown', e => { e.preventDefault(); try { hold.setPointerCapture(e.pointerId); } catch (_) {} press(); });
    hold.addEventListener('pointerup', release);
    hold.addEventListener('pointercancel', release);
    hold.addEventListener('lostpointercapture', release);
    hold.addEventListener('keydown', e => { if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) { e.preventDefault(); press(); } });
    hold.addEventListener('keyup', e => { if (e.key === ' ' || e.key === 'Enter') release(); });
    hold.addEventListener('blur', release);
    document.getElementById('run-auto').addEventListener('click', () => { if (stage === 2) { holding = false; lift = 100; drawGauge(); later(() => stage === 2 && setStage(3), 300); } });

    /* skip and play again work at any time */
    skip.addEventListener('click', () => { skipped = true; setStage(3); });
    document.getElementById('again').addEventListener('click', reset);
    reset();
  }

  /* refresh the scroll positions once the fonts and photos have loaded */
  addEventListener('load', () => ScrollTrigger.refresh());
})();
