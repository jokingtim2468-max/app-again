/* Home page: the thermostat dial (scroll-linked reading + setpoint control) and the symptom finder.
   GSAP, ScrollTrigger and Lenis come from vendor/ and load before this file. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const hero = document.querySelector('.dial-hero'); if (!hero) return;
  const hasGsap = typeof gsap !== 'undefined' && typeof ScrollTrigger !== 'undefined';
  if (hasGsap) gsap.registerPlugin(ScrollTrigger);
  if (hasGsap && !reduce && typeof Lenis !== 'undefined') {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* ===== the dial =====
     The number is an illustration of the indoor reading. It starts at BIZ.startTemp and eases to the
     setpoint as the visitor scrolls through the hero. The setpoint itself is the visitor's to move. */
  const NS = 'http://www.w3.org/2000/svg';
  const C = 200, R = 168, A0 = -135, SPAN = 270, MIN = 60, MAX = 85;
  const svg = document.getElementById('setpoint'), arc = document.getElementById('arc'), knob = document.getElementById('knob');
  const ticks = document.getElementById('ticks'), out = document.getElementById('reading'), setv = document.getElementById('setv');
  const HOT = [255, 112, 67], COOL = [124, 194, 255];     // heat orange to cool sky, as the room cools
  const pt = (a, r = R) => { const t = a * Math.PI / 180; return [C + r * Math.sin(t), C - r * Math.cos(t)]; };  // angle from 12 o'clock, clockwise
  const toA = v => A0 + SPAN * (v - MIN) / (MAX - MIN);

  for (let i = 0; i <= 25; i++) {                          // one tick per degree F, a longer one every 5
    const maj = i % 5 === 0, a = A0 + SPAN * i / 25, [x1, y1] = pt(a, 146), [x2, y2] = pt(a, maj ? 158 : 153);
    const l = document.createElementNS(NS, 'line');
    l.setAttribute('x1', x1.toFixed(2)); l.setAttribute('y1', y1.toFixed(2)); l.setAttribute('x2', x2.toFixed(2)); l.setAttribute('y2', y2.toFixed(2));
    if (maj) l.setAttribute('class', 'maj'); ticks.appendChild(l);
  }

  let set = BIZ.setpoint, prog = 0;

  function paintDial() {
    const a1 = toA(set), [x0, y0] = pt(A0), [x1, y1] = pt(a1), large = (a1 - A0) > 180 ? 1 : 0;
    arc.setAttribute('d', set <= MIN ? '' : `M${x0.toFixed(2)} ${y0.toFixed(2)} A${R} ${R} 0 ${large} 1 ${x1.toFixed(2)} ${y1.toFixed(2)}`);
    const [kx, ky] = pt(a1); knob.setAttribute('cx', kx.toFixed(2)); knob.setAttribute('cy', ky.toFixed(2));
    svg.setAttribute('aria-valuenow', set); svg.setAttribute('aria-valuetext', `Setpoint ${set} degrees`);
    setv.textContent = set; paintReading();
  }
  function paintReading() {
    out.style.color = '#fff';
  }
  const setSet = v => { v = Math.round(Math.min(MAX, Math.max(MIN, v))); if (v !== set) { set = v; paintDial(); } };
  const setP = p => { prog = Math.min(1, Math.max(0, p)); paintReading(); };

  /* pointer: the dial reads the angle under the finger or mouse; the dead zone at the bottom snaps to the nearer end */
  const fromEvt = e => { const r = svg.getBoundingClientRect();
    const dx = (e.clientX - r.left) / r.width * 400 - 200, dy = (e.clientY - r.top) / r.height * 400 - 200;
    const a = Math.atan2(dx, -dy) * 180 / Math.PI;
    if (a > 135) return MAX; if (a < -135) return MIN;
    return MIN + (MAX - MIN) * (a + 135) / SPAN; };
  let drag = false;
  svg.addEventListener('pointerdown', e => { drag = true; svg.setPointerCapture(e.pointerId); setSet(fromEvt(e)); });
  svg.addEventListener('pointermove', e => { if (drag) setSet(fromEvt(e)); });
  const endDrag = () => { drag = false; };
  svg.addEventListener('pointerup', endDrag); svg.addEventListener('pointercancel', endDrag);
  /* keyboard: arrows one degree, Page Up and Down five, Home and End to the limits */
  svg.addEventListener('keydown', e => {
    const step = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1 }[e.key];
    let v = null;
    if (step) v = set + step; else if (e.key === 'PageUp') v = set + 5; else if (e.key === 'PageDown') v = set - 5;
    else if (e.key === 'Home') v = MIN; else if (e.key === 'End') v = MAX;
    if (v === null) return; e.preventDefault(); setSet(v);
  });

  paintDial(); setP(0);

  /* scroll drives the reading: it falls from the start reading to the setpoint over the hero's own scroll distance.
     No pinning: the dial scrolls away naturally, so the top bar and the rest of the page keep their normal flow. */
  if (hasGsap) {
    if (!reduce) gsap.from('.dial svg', { opacity: 0, scale: .94, duration: 1.1, ease: 'expo.out' });
    const st = ScrollTrigger.create({ trigger: hero, start: 'top top', end: 'bottom top', onUpdate: s => setP(s.progress) });
    setP(st.progress);
    addEventListener('load', () => ScrollTrigger.refresh());
  } else {
    const onS = () => setP(Math.min(1, scrollY / Math.max(1, hero.offsetHeight)));
    addEventListener('scroll', onS, { passive: true }); onS();
  }

  /* ===== symptom picker: the visitor picks what the system is doing; the panel lists what to tell us when booking ===== */
  const SYM = [
    { label: 'Not cooling', hint: 'Runs, but the air is warm',
      tell: ['When it started.', 'What the thermostat is set to.', 'Whether the outdoor fan is turning.'] },
    { label: 'Short cycling', hint: 'Turns on and off every few minutes',
      tell: ['Roughly how long it runs and how long it rests.', 'Where the thermostat sits in the house.', 'When the filter was last changed.'] },
    { label: 'Ice on the line', hint: 'Frost or ice on the copper line or indoor coil',
      tell: ['Where you see the ice.', 'Whether it has happened before.', 'A photo, if you can take one.'] },
    { label: 'Water at the air handler', hint: 'Puddles or drips near the indoor unit',
      tell: ['Where the water is.', 'How much, and since when.', 'A photo of the indoor unit.'] },
    { label: 'A new noise', hint: 'A buzz, squeal, grind or rattle that is new',
      tell: ['What it sounds like: buzz, squeal, grind, click or rattle.', 'When it happens: starting up, running, or stopping.', 'A short video, so the tech can hear it.'] }
  ];
  const list = document.getElementById('sym-list'), panel = document.getElementById('sym-panel');
  if (list && panel) {
    list.innerHTML = SYM.map((s, i) => `<li><button type="button" aria-pressed="${i === 0}" data-i="${i}">${s.label}<small>${s.hint}</small></button></li>`).join('');
    const show = i => {
      list.querySelectorAll('button').forEach((b, k) => b.setAttribute('aria-pressed', k === i));
      const s = SYM[i];
      panel.innerHTML = `<h3>${s.label}</h3><p class="why">${s.hint}.</p>
        <h4>Tell us when you book</h4>
        <ul class="checks">${s.tell.map(c => `<li>${c}</li>`).join('')}</ul>
        <a class="btn" href="book.html">Book a visit for this</a>`;
    };
    list.addEventListener('click', e => { const b = e.target.closest('button[data-i]'); if (b) show(+b.dataset.i); });
    show(0);
  }
})();
