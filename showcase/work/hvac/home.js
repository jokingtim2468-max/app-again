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

  /* ===== Fix the AC: find the fault -> clean the coil -> set the thermostat ===== */
  const fix = document.getElementById('fix'); if (!fix) return;
  const panes = fix.querySelectorAll('.fx-pane'), lis = document.querySelectorAll('.fx-steps li');
  const done = fix.querySelector('.fx-done'), skip = fix.querySelector('.fx-skip');
  const INFO = {
    cap: ['Capacitor', 'Bulged on top and reading 12 µF on a 45 µF part. It gives the fan motor its start kick, so the fan just hums.', 'Reads in spec. The capacitor is fine.'],
    motor: ['Fan motor', 'The windings are open: no reading across them. The motor itself has failed.', 'Spins free and the windings read normal. Not the motor.'],
    contactor: ['Contactor', 'The contacts are pitted black and no power gets through to the fan.', 'Pulls in with a click and passes full voltage. Not the contactor.'],
    coil: ['Condenser coil', 'Packed with dust and grass. It needs a clean, but it wouldn\'t stop the fan. We\'ll get to it next.']
  };
  let stage = 0, fault, target, game = null, mudImg, grimeImg, unitImg, maskImg;
  const setStage = i => {
    stage = i; fix.dataset.stage = i; fix.dataset.progress = 0;
    panes.forEach((p, k) => p.classList.toggle('on', k === i));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    done.hidden = i < 3; skip.hidden = i >= 3;
    if (i === 1) startCoil();
    if (i === 2) { const t = document.getElementById('temp'); t.value = 84; paintRoom(84); }
    if (i === 3) { document.getElementById('tdone').textContent = target; if (!reduce) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' }); done.querySelector('.btn').focus({ preventScroll: true }); }
  };
  const reset = () => {
    fault = ['cap', 'motor', 'contactor'][Math.random() * 3 | 0];          // a different failed part each play
    target = 68 + (Math.random() * 5 | 0);                                    // and a different thermostat target
    document.getElementById('tgt').textContent = target;
    fix.querySelectorAll('.part').forEach(b => b.className = 'part');
    fix.querySelector('[data-pane="0"] .fx-hint').textContent = "The fan isn't spinning. Tap the parts to test them and find the one that failed.";
    game = null; setStage(0);
  };
  fix.querySelectorAll('.part').forEach(b => b.addEventListener('click', () => {
    if (stage !== 0) return;
    const k = b.dataset.part, hint = fix.querySelector('[data-pane="0"] .fx-hint'), [name, bad, good] = INFO[k];
    if (k === fault) { b.className = 'part bad'; hint.textContent = `Found it. ${name}: ${bad}`; fix.dataset.progress = 100; setTimeout(() => stage === 0 && setStage(1), 2200); }
    else { b.className = 'part ok'; hint.textContent = k === 'coil' ? `${name}: ${bad}` : `${name}: ${good}`; }
  }));

  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const imgs = Promise.all(['img/unit.jpg', 'img/coil-mask.png', 'img/mud.webp', 'img/grime-1.webp'].map(load))
    .then(([u, m, mu, g]) => { unitImg = u; maskImg = m; mudImg = mu; grimeImg = g; });
  function startCoil() {
    if (game) return;
    game = true;
    imgs.then(() => ServiceGame({ root: document.getElementById('service-game'), label: 'AC unit: drag across the coil to clean it', W: 800, H: 600, reduce,
      drawBase: photoBase(unitImg), drawMask: imageMask(maskImg),
      stages: [{ name: 'Clean the coil', icon: '💧', hint: 'Hose the dirt out of the coil fins: drag across the grille.', mode: 'erase', radius: 34, goal: .85, strength: .5, rinse: true,
        fill: grimeFill([grimeImg], mudImg) }],
      doneText: 'Coil clean. Air moves through it again.',
      onDone: () => setTimeout(() => stage === 1 && setStage(2), 900) }))
      .then(() => { const st = fix.querySelector('.sg-stage'); new MutationObserver(() => fix.dataset.progress = st.dataset.progress || 0).observe(st, { attributes: true }); ScrollTrigger.refresh(); })
      .catch(e => { console.error(e); document.getElementById('service-game').innerHTML = '<p>The coil step could not load. Use "Skip to the result" below.</p>'; });
  }

  const room = document.getElementById('room'), tval = document.getElementById('tval'), thint = document.getElementById('thint');
  const paintRoom = v => { const k = (v - 64) / 20;    // 1 = hot and amber, 0 = cool
    room.style.filter = `sepia(${.55 * k}) saturate(${1 + .5 * k}) hue-rotate(${-14 * k}deg) brightness(${1 + .05 * k})`; tval.textContent = v; };
  document.getElementById('temp').addEventListener('input', e => {
    const v = +e.target.value; paintRoom(v); fix.dataset.progress = Math.round((84 - v) / (84 - target) * 100);
    if (v === target) { thint.textContent = 'Cooling. Give it a few minutes.'; setTimeout(() => stage === 2 && +e.target.value === target && setStage(3), 700); }
    else thint.innerHTML = v > target ? `Turn it down to <b>${target}</b>°F.` : `Bit cold. Bring it back up to <b>${target}</b>°F.`;
  });
  skip.addEventListener('click', () => { paintRoom(target); setStage(3); });
  document.getElementById('again').addEventListener('click', () => { document.getElementById('service-game').innerHTML = ''; reset(); });
  reset();
  addEventListener('load', () => ScrollTrigger.refresh());
})();
