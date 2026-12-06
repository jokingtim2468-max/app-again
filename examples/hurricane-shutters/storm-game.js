/* "Shutter the house": cover each window with its panel, lock the latches in the manual's order, hold the storm.
   Plain DOM, no canvas. Pointer drag or click-to-pick, keyboard (Enter, arrows), and "Do this step for me". */
(() => {
  const root = document.getElementById('storm'); if (!root) return;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const stage = document.getElementById('sg-stage'), tray = document.getElementById('tray');
  const latchRow = document.getElementById('latches'), manualEl = document.getElementById('manual');
  const gauge = document.getElementById('gauge'), windHint = document.getElementById('wind-hint'), stormName = document.getElementById('storm-name');
  const panes = root.querySelectorAll('.sg-pane'), done = root.querySelector('.sg-done'), skip = root.querySelector('.skip');
  const cta = document.getElementById('cta'), again = document.getElementById('again');
  const hint = root.querySelector('[data-pane="0"] .hint');
  const autoBtns = root.querySelectorAll('[data-auto]');

  /* window positions in the 800x600 game photo (px). Measured on the photo; each panel is for one window. */
  const W = 800, H = 600;
  const WINDOWS = [
    { label: 'upper left window', box: [120, 150, 195, 295] },
    { label: 'upper middle window', box: [265, 150, 340, 295] },
    { label: 'upper right window', box: [548, 80, 640, 255] },
    { label: 'lower right window', box: [512, 388, 595, 555] }
  ];
  const STORMS = ['Light', 'Strong', 'Severe'];
  const CTAS = ['Get a shutter quote', 'Book a storm-prep visit', 'Get my free shutter quote'];
  const LATCH_NAMES = ['Upper left', 'Upper middle', 'Upper right', 'Lower right'];

  const shuffle = a => { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.random() * (i + 1) | 0; [a[i], a[j]] = [a[j], a[i]]; } return a; };
  const pct = (x, y, w, h) => `left:${x / W * 100}%;top:${y / H * 100}%;width:${w / W * 100}%;height:${h / H * 100}%`;
  const pad = 5;

  /* ---- build the window targets and the closed-shutter overlays ---- */
  const targets = WINDOWS.map((w, i) => {
    const [x0, y0, x1, y1] = w.box;
    const t = document.createElement('button');
    t.type = 'button'; t.className = 'target'; t.dataset.i = i;
    t.setAttribute('aria-label', `Place a panel on the ${w.label}`);
    t.style.cssText = pct(x0 - pad, y0 - pad, x1 - x0 + pad * 2, y1 - y0 + pad * 2);
    const shutter = document.createElement('i'); shutter.className = 'shutter'; shutter.setAttribute('aria-hidden', 'true');
    t.appendChild(shutter);
    stage.appendChild(t);
    return t;
  });
  const latches = WINDOWS.map((w, i) => {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'latch'; b.dataset.i = i; b.textContent = LATCH_NAMES[i];
    latchRow.appendChild(b);
    return b;
  });

  /* ---- state ---- */
  let stage_ = 0, selected = null, covered = [false, false, false, false], latchOrder = [], nextLatch = 0, busy = false, timers = [];
  const later = (fn, ms) => { const id = setTimeout(fn, reduce ? 0 : ms); timers.push(id); return id; };
  const clearTimers = () => { timers.forEach(clearTimeout); timers = []; };
  const setHint = (msg) => { hint.textContent = msg; };
  const progress = () => {
    if (stage_ >= 3) { root.dataset.progress = 100; return; }
    const within = stage_ === 0 ? covered.filter(Boolean).length / 4 : stage_ === 1 ? nextLatch / 4 : 0;
    root.dataset.progress = Math.round((stage_ + within) / 3 * 100);
  };
  const showPane = i => { panes.forEach((p, k) => p.classList.toggle('on', k === i)); };
  const setStage = i => {
    stage_ = i; root.dataset.stage = i;
    document.querySelectorAll('.fx-steps li').forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    showPane(Math.min(i, 2));
    skip.hidden = i >= 3;
    progress();
  };

  /* ---- step 1: panels onto windows ---- */
  const pickPanel = (k) => {
    selected = k;
    tray.querySelectorAll('.panel').forEach(p => p.setAttribute('aria-pressed', p.dataset.k == k ? 'true' : 'false'));
    setHint(`Panel for the ${WINDOWS[k].label} is picked up. Press Enter on that window, or drag it there.`);
  };
  const place = (k, i) => {
    /* k: panel index, i: window index */
    if (covered[k]) return false;
    if (k !== i) { setHint(`That panel goes on the ${WINDOWS[k].label}. Pick up the panel for the ${WINDOWS[i].label} instead.`); return false; }
    covered[k] = true; selected = null;
    targets[k].classList.add('covered');
    const p = tray.querySelector(`.panel[data-k="${k}"]`); if (p) p.hidden = true;
    progress();
    const left = covered.filter(c => !c).length;
    if (left === 0) { setHint('All four windows covered. Now lock the latches.'); later(() => { setStage(1); startLatches(); }, 700); }
    else setHint(`${left} window${left > 1 ? 's' : ''} still open.`);
    return true;
  };

  const buildTray = () => {
    tray.innerHTML = '';
    shuffle(WINDOWS.map((_, k) => k)).forEach(k => {
      const p = document.createElement('button');
      p.type = 'button'; p.className = 'panel'; p.dataset.k = k;
      p.setAttribute('aria-pressed', 'false'); p.setAttribute('aria-label', `Storm panel for the ${WINDOWS[k].label}`);
      const art = document.createElement('i'); art.setAttribute('aria-hidden', 'true');
      const name = document.createElement('span'); name.textContent = WINDOWS[k].label.replace(/^./, c => c.toUpperCase());
      p.append(art, name);
      tray.appendChild(p);
      bindDrag(p, k);
    });
  };

  function bindDrag(p, k) {
    let sx = 0, sy = 0, moved = false, id = null;
    p.addEventListener('pointerdown', e => {
      if (covered[k]) return;
      sx = e.clientX; sy = e.clientY; moved = false; id = e.pointerId; p.setPointerCapture(id);
      p.classList.add('drag');
    });
    p.addEventListener('pointermove', e => {
      if (id !== e.pointerId) return;
      const dx = e.clientX - sx, dy = e.clientY - sy;
      if (!moved && Math.hypot(dx, dy) > 6) moved = true;
      if (moved) p.style.transform = `translate(${dx}px,${dy}px)`;
    });
    const end = e => {
      if (id !== e.pointerId) return;
      id = null; p.classList.remove('drag');
      if (!moved) { p.style.transform = ''; pickPanel(k); return; }
      const r = p.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
      const hit = targets.findIndex(t => {
        const b = t.getBoundingClientRect();
        return cx > b.left - 10 && cx < b.right + 10 && cy > b.top - 10 && cy < b.bottom + 10;
      });
      p.style.transform = '';
      if (hit === -1) setHint(`Drop the panel on its window. The one for the ${WINDOWS[k].label} is labelled in the tray.`);
      else place(k, hit);
    };
    p.addEventListener('pointerup', end);
    /* keyboard Enter fires a click with detail 0; pointer taps are handled above */
    p.addEventListener('click', e => { if (e.detail === 0 && !covered[k]) pickPanel(k); });
    p.addEventListener('pointercancel', () => { id = null; p.classList.remove('drag'); p.style.transform = ''; });
  }

  targets.forEach((t, i) => t.addEventListener('click', () => {
    if (stage_ !== 0 || covered[i]) return;
    if (selected === null) { setHint('Pick up a panel first, then press Enter on its window.'); return; }
    place(selected, i);
  }));

  /* ---- step 2: latches in the order the manual shows ---- */
  function startLatches() {
    latchOrder = shuffle([0, 1, 2, 3]); nextLatch = 0;
    manualEl.textContent = latchOrder.map(i => LATCH_NAMES[i].toLowerCase()).join(', then ');
    const rows = shuffle(latchOrder.slice());
    latchRow.innerHTML = '';
    rows.forEach(i => latchRow.appendChild(latches[i]));
    latches.forEach(l => { l.disabled = false; l.classList.remove('locked', 'wrong'); });
    setHint(`Next: ${LATCH_NAMES[latchOrder[0]].toLowerCase()} latch.`);
    latches[latchOrder[0]].focus({ preventScroll: true });
    progress();
  }
  const lock = (i) => {
    if (busy || stage_ !== 1) return false;
    if (i !== latchOrder[nextLatch]) {
      const b = latches[i]; b.classList.remove('wrong'); void b.offsetWidth; b.classList.add('wrong');
      setHint(`Not that one. The manual says ${LATCH_NAMES[latchOrder[nextLatch]].toLowerCase()} latch next.`);
      return false;
    }
    latches[i].classList.add('locked'); latches[i].disabled = true;
    nextLatch++; progress();
    if (nextLatch === 4) { setHint('All latches locked.'); later(startWind, 600); }
    else { setHint(`Next: ${LATCH_NAMES[latchOrder[nextLatch]].toLowerCase()} latch.`); latches[latchOrder[nextLatch]].focus({ preventScroll: true }); }
    return true;
  };
  latches.forEach((b, i) => b.addEventListener('click', () => lock(i)));
  /* arrows move focus across the latch row (roving), Enter or Space locks (native button) */
  latchRow.addEventListener('keydown', e => {
    if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key)) return;
    const list = [...latchRow.querySelectorAll('.latch:not(:disabled)')];
    if (!list.length) return;
    const at = list.indexOf(document.activeElement);
    const dir = (e.key === 'ArrowLeft' || e.key === 'ArrowUp') ? -1 : 1;
    list[(at + dir + list.length) % list.length].focus();
    e.preventDefault();
  });

  /* ---- step 3: the storm ---- */
  function startWind() {
    setStage(2);
    const name = STORMS[Math.random() * STORMS.length | 0];
    stormName.textContent = name.toLowerCase();
    gauge.style.transform = 'scaleY(0)';
    windHint.textContent = 'The storm builds. Every window is covered.';
    const dur = reduce ? 1 : 4500, t0 = performance.now();
    busy = true;
    const frame = now => {
      const k = Math.min(1, (now - t0) / dur);
      gauge.style.transform = `scaleY(${k})`;
      root.dataset.progress = Math.min(100, Math.round((2 + k) / 3 * 100));
      if (k < 1) requestAnimationFrame(frame);
      else { busy = false; windHint.textContent = 'The house stays dry.'; later(finish, 500); }
    };
    requestAnimationFrame(frame);
  }
  function finish() {
    setStage(3);
    done.hidden = false;
    cta.textContent = CTAS[Math.random() * CTAS.length | 0];
    if (!reduce && window.gsap) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' });
    again.focus({ preventScroll: true });
  }

  /* ---- "Do this step for me" and "Skip to the result" ---- */
  autoBtns.forEach(b => b.addEventListener('click', () => {
    clearTimers();
    if (b.dataset.auto === '0') {
      if (stage_ !== 0) return;
      let k = 0;
      const step = () => { if (k >= 4) return; if (!covered[k]) place(k, k); k++; later(step, 350); };
      step();
    } else if (stage_ === 1) {
      let n = 0;
      const step = () => { if (n >= 4 || busy) return; lock(latchOrder[nextLatch]); n++; later(step, 350); };
      step();
    }
  }));
  skip.addEventListener('click', () => {
    clearTimers(); busy = false;
    covered = [true, true, true, true]; targets.forEach(t => t.classList.add('covered'));
    tray.querySelectorAll('.panel').forEach(p => p.hidden = true);
    latches.forEach(l => { l.classList.add('locked'); l.disabled = true; });
    nextLatch = 4; latchOrder = [0, 1, 2, 3];
    setStage(3); stormName.textContent = 'severe'; done.hidden = false;
    cta.textContent = CTAS[0];
  });
  again.addEventListener('click', () => { clearTimers(); busy = false; reset(); });

  function reset() {
    covered = [false, false, false, false]; selected = null; nextLatch = 0; latchOrder = [];
    targets.forEach(t => t.classList.remove('covered'));
    latches.forEach(l => { l.disabled = false; l.classList.remove('locked', 'wrong'); });
    done.hidden = true; buildTray(); setStage(0);
    setHint('Drag each panel onto its window. On a keyboard, press Enter on a panel, then Enter on its window.');
    manualEl.textContent = '';
    gauge.style.transform = 'scaleY(0)';
  }
  reset();
})();
