/* "Fix the AC": find the failed part -> clean the coil -> set the thermostat.
   Step config and behaviour come from the HVAC game in templates/hvac-site (home.js), moved here.
   Needs service-game.js (ServiceGame, photoBase, imageMask, grimeFill) to load first. */
(() => {
  const fix = document.getElementById('fx'); if (!fix || typeof ServiceGame === 'undefined') return;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const panes = fix.querySelectorAll('.fx-pane'), lis = document.querySelectorAll('#fx-track li');
  const done = document.getElementById('fx-done'), skipAll = document.getElementById('skip-all');
  const hint0 = document.getElementById('hint0'), host = document.getElementById('service-game');
  const tlead = document.getElementById('tlead');
  const room = document.getElementById('room'), tval = document.getElementById('tval');
  const temp = document.getElementById('temp'), tgt = document.getElementById('tgt'), tdone = document.getElementById('tdone');
  const INFO = {
    cap: ['Capacitor', 'Bulged on top and reading 12 µF on a 45 µF part. It gives the fan motor its start kick, so the fan just hums.', 'Reads in spec. The capacitor is fine.'],
    motor: ['Fan motor', 'The windings are open: no reading across them. The motor itself has failed.', 'Spins free and the windings read normal. Not the motor.'],
    contactor: ['Contactor', 'The contacts are pitted black and no power gets through to the fan.', 'Pulls in with a click and passes full voltage. Not the contactor.'],
    coil: ['Condenser coil', 'Packed with dust and grass. It needs a clean, but it would not stop the fan. We will get to it next.']
  };
  let stage = 0, fault, target, game = false, sg = null, assets = null;
  let mo = null;

  /* photos load only when the coil step opens, so the first screen stays light */
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const getAssets = () => assets || (assets = Promise.all(['img/unit.jpg', 'img/coil-mask.png', 'img/mud.webp', 'img/grime-1.webp'].map(load)));

  const paintRoom = v => { const k = (v - 64) / 20;   // 1 = hot and amber, 0 = cool
    room.style.filter = `sepia(${(.55 * k).toFixed(3)}) saturate(${(1 + .5 * k).toFixed(3)}) hue-rotate(${(-14 * k).toFixed(2)}deg) brightness(${(1 + .05 * k).toFixed(3)})`;
    tval.textContent = v; };

  function startCoil() {
    if (game) return; game = true;
    host.innerHTML = '<p class="fx-hint" role="status">Loading the coil photo.</p>';
    getAssets().then(([u, m, mu, g]) => {
      if (stage !== 1) return;
      host.innerHTML = '';
      sg = ServiceGame({ root: host, label: 'AC coil: drag across the fins to hose the dirt out', W: 800, H: 600, reduce,
        drawBase: photoBase(u), drawMask: imageMask(m),
        stages: [{ name: 'Clean the coil', icon: '', hint: 'Hose the dirt out of the coil fins: drag across the grille.', mode: 'erase', radius: 34, goal: .85, strength: .5, rinse: true,
          fill: grimeFill([g], mu) }],
        doneText: 'Coil clean. Air moves through it again.',
        onDone: () => setTimeout(() => stage === 1 && setStage(2), 900) });
      const st = host.querySelector('.sg-stage');
      if (st) { mo = new MutationObserver(() => { fix.dataset.progress = st.dataset.progress || 0; }); mo.observe(st, { attributes: true }); }
      if (window.ScrollTrigger) ScrollTrigger.refresh();
    }).catch(e => { console.error(e); host.innerHTML = '<p class="fx-hint">The coil step could not load. Use "Skip to the result" below.</p>'; });
  }

  const setStage = i => {
    stage = i; fix.dataset.stage = i; fix.dataset.progress = 0;
    panes.forEach((p, k) => p.classList.toggle('on', k === i));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    done.hidden = i < 3; skipAll.hidden = i >= 3;
    if (i === 1) startCoil();
    if (i === 2) { temp.value = 84; paintRoom(84); tlead.textContent = 'Turn it down to'; tgt.textContent = target; }
    if (i === 3) { tdone.textContent = target; if (!reduce && window.gsap) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' });
      done.querySelector('.btn').focus({ preventScroll: true }); }
  };

  const reset = () => {
    fault = ['cap', 'motor', 'contactor'][Math.random() * 3 | 0];   // a different failed part each play
    target = 68 + (Math.random() * 5 | 0);                             // and a different thermostat target
    tgt.textContent = target;
    fix.querySelectorAll('.part').forEach(b => b.className = 'part');
    hint0.textContent = 'The fan is not turning. Tap the parts to test them and find the one that failed.';
    if (sg && sg.destroy) sg.destroy(); sg = null; if (mo) mo.disconnect(); mo = null;
    host.innerHTML = ''; game = false; setStage(0);
  };

  /* step 1: test the parts; the failed one is random each play */
  fix.querySelectorAll('.part').forEach(b => b.addEventListener('click', () => {
    if (stage !== 0) return;
    const k = b.dataset.part, [name, bad, good] = INFO[k];
    if (k === fault) { b.className = 'part bad'; hint0.textContent = `Found it. ${name}: ${bad}`; fix.dataset.progress = 100;
      setTimeout(() => stage === 0 && setStage(1), 2200); }
    else { b.className = 'part ok'; hint0.textContent = k === 'coil' ? `${name}: ${bad}` : `${name}: ${good}`; }
  }));

  /* step 3: the thermostat; a native range input, so arrow keys, touch and mouse all work */
  temp.addEventListener('input', e => {
    const v = +e.target.value; paintRoom(v); fix.dataset.progress = Math.max(0, Math.round((84 - v) / (84 - target) * 100));
    if (v === target) { tlead.textContent = 'Cooling. Give it a few minutes.'; tgt.textContent = target; setTimeout(() => stage === 2 && +temp.value === target && setStage(3), 700); }
    else { tlead.textContent = v > target ? 'Turn it down to' : 'Bit cold. Bring it back up to'; tgt.textContent = target; }
  });

  skipAll.addEventListener('click', () => { paintRoom(target); setStage(3); });
  document.getElementById('again').addEventListener('click', reset);
  reset();
})();
