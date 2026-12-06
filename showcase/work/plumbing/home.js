/* Home page motion (GSAP + Lenis, bundled in vendor/) and the "Stop the leak" game. */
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

  /* ===== Stop the leak: find the leak -> snug the fitting -> run the tap ===== */
  const fix = document.getElementById('fix'); if (!fix) return;
  const panes = fix.querySelectorAll('.fx-pane'), lis = document.querySelectorAll('.fx-steps li');
  const done = fix.querySelector('.fx-done'), skip = fix.querySelector('.fx-skip');
  const hint0 = fix.querySelector('[data-pane="0"] .fx-hint');
  const dial = document.getElementById('dial'), turnBtn = document.getElementById('turn'), thint = document.getElementById('thint');
  const needle = fix.querySelector('.needle'), runBtn = document.getElementById('run'), rhint = document.getElementById('rhint');
  const INFO = {
    supply: ['Supply valve', 'The compression nut at the valve is weeping. The ferrule has let go, so a drip runs down onto the cabinet floor.', 'Dry and tight. This valve is fine.'],
    flex: ['Braided hose', 'The hose has split near the top. A fine spray comes out when the line is under pressure.', 'Dry along its whole length. The hose is fine.'],
    joint: ['Top joint', 'The joint at the top is seeping at the threads. That is where the drip starts.', 'Dry and tight. The top joint is fine.'],
    drain: ['Drain pipe', 'The slip nut under the drain has a cracked washer. Water runs down the pipe when the sink drains.', 'Dry joint and a good washer. Not the drain.']
  };
  let stage = 0, fault, turns = 3, turned = 0, runTimer = 0, runT = 0;
  const setStage = i => {
    stage = i; fix.dataset.stage = i; fix.dataset.progress = i === 3 ? 100 : 0;
    panes.forEach((p, k) => p.classList.toggle('on', k === i));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    done.hidden = i < 3; skip.hidden = i >= 3;
    if (i === 1) { turned = 0; paintTurn(); thint.textContent = `Snug the nut one quarter turn at a time. ${turns} quarter turns to go.`; }
    if (i === 2) { clearInterval(runTimer); runT = 0; paintRun(0); rhint.textContent = 'Open the tap and watch the joint and the gauge.'; runBtn.disabled = false; }
    if (i === 3) { clearInterval(runTimer); if (!reduce) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' }); done.querySelector('.btn').focus({ preventScroll: true }); }
  };
  const reset = () => {
    fault = ['supply', 'flex', 'joint', 'drain'][Math.random() * 4 | 0];   // a different leaking part each play
    turns = 3 + (Math.random() * 3 | 0);                                    // and a different number of quarter turns
    fix.querySelectorAll('.part').forEach(b => b.className = 'part');
    hint0.textContent = 'Water is dripping under the sink. Tap each part to check it and find the one that leaks.';
    setStage(0);
  };

  fix.querySelectorAll('.part').forEach(b => b.addEventListener('click', () => {
    if (stage !== 0) return;
    const k = b.dataset.part, [name, bad, good] = INFO[k];
    if (k === fault) { b.className = 'part bad'; hint0.textContent = `Found it. ${name}: ${bad}`; fix.dataset.progress = 100; setTimeout(() => stage === 0 && setStage(1), 2200); }
    else { b.className = 'part ok'; hint0.textContent = `${name}: ${good}`; }
  }));

  /* step 2: each press turns the nut a quarter; the torque mark lines up at the right count */
  const paintTurn = () => { dial.style.setProperty('--r', turned * 90 + 'deg'); dial.classList.toggle('ok', turned >= turns); };
  turnBtn.addEventListener('click', () => {
    if (stage !== 1) return;
    turned++; paintTurn(); fix.dataset.progress = Math.round(turned / turns * 100);
    if (turned >= turns) { thint.textContent = 'Mark lined up. Snug, not cranked.'; setTimeout(() => stage === 1 && setStage(2), 900); }
    else thint.textContent = `Quarter turn. ${turns - turned} to go.`;
  });

  /* step 3: run the tap, the gauge settles and the joint stays dry */
  const paintRun = p => { needle.style.setProperty('--n', (-120 + 160 * p) + 'deg'); fix.dataset.progress = Math.round(p * 100); };
  runBtn.addEventListener('click', () => {
    if (stage !== 2 || runTimer) return;
    runBtn.disabled = true; rhint.textContent = 'Water running. Watching the joint.';
    const dur = reduce ? 1 : 2600, t0 = performance.now();
    runTimer = setInterval(() => {
      const p = Math.min(1, (performance.now() - t0) / dur); paintRun(p);
      if (p >= 1) { clearInterval(runTimer); runTimer = 0; rhint.textContent = 'Steady pressure and no drip. The joint holds.'; setTimeout(() => stage === 2 && setStage(3), 900); }
    }, 50);
  });

  skip.addEventListener('click', () => setStage(3));
  document.getElementById('again').addEventListener('click', () => { clearInterval(runTimer); runTimer = 0; reset(); });
  reset();
  addEventListener('load', () => ScrollTrigger.refresh());
})();
