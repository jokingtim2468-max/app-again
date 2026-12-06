/* "Pick the film" game: 1) pick the shade (legal check), 2) squeegee the bubbles out (ServiceGame erase),
   3) read the cabin (illustrative gauge). Randomised every play: which real window photo, the starting shade,
   the bubble layout. Keyboard works (range slider, buttons, arrow keys in the squeegee step). Skip works before anything loads. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const $ = id => document.getElementById(id);
  const root = $('tint-game');
  if (!root) return;

  /* Real window photos (800x600). poly = glass outline in those pixels; limit = Florida minimum light let in (%). */
  const WINDOWS = [
    { label: 'Rear side window', short: 'rear side', src: 'img/win-rear.jpg', limit: 15, cite: 'Fla. Stat. 316.2954',
      poly: [[86.17, 122.19], [713.83, 151.77], [671.38, 416.72], [115.76, 416.72]] },
    { label: 'Front side window', short: 'front side', src: 'img/win-front.jpg', limit: 28, cite: 'Fla. Stat. 316.2953',
      poly: [[400, 172.35], [632.8, 187.78], [668.81, 411.58], [490.03, 350.48], [335.69, 331.19]] }
  ];
  const clipOf = w => 'polygon(' + w.poly.map(([x, y]) => (x / 8).toFixed(2) + '% ' + (y / 6).toFixed(2) + '%').join(', ') + ')';
  const MIN = 5, MAX = 70;

  const panes = root.querySelectorAll('.tg-pane'), lis = document.querySelectorAll('.tg-steps li');
  const range = $('tg-range'), out = $('tg-out'), legal = $('tg-legal'), useBtn = $('tg-use'), doBtn = root.querySelector('.tg-do');
  const done = root.querySelector('.tg-done'), skip = root.querySelector('.tg-skip'), again = $('tg-again');
  const viewImg = $('tg-img'), shadeEl = $('tg-shade'), tagEl = $('tg-tag');
  const afterImg = $('after-img'), afterShade = $('after-shade'), afterOut = $('after-out');
  const needle = $('needle'), cabinBtn = $('tg-cabin');

  let stage = 0, win = null, start = 40, vlt = 40, sg = null, bubbleImg = null, loaded = false;

  const loadImg = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  Promise.all([loadImg('img/bubbles.jpg'), ...WINDOWS.map(w => loadImg(w.src))])
    .then(([b, ...ws]) => { bubbleImg = b; ws.forEach((im, k) => WINDOWS[k].img = im); loaded = true; })
    .catch(e => console.error('Window photos did not load', e));

  const legalFor = (v, w) => v >= w.limit;
  const legalNote = (v, w) => legalFor(v, w)
    ? `Legal for the ${w.label.toLowerCase()}: ${v}% of light gets in, and the minimum is ${w.limit}% (${w.cite}).`
    : `Too dark for the ${w.label.toLowerCase()}. Florida needs at least ${w.limit}% of light in (${w.cite}). Lighten the shade.`;

  function applyShade(v) {
    vlt = Math.max(MIN, Math.min(MAX, Math.round(v)));
    range.value = vlt; out.textContent = vlt;
    shadeEl.style.opacity = (1 - vlt / 100).toFixed(2);
    legal.textContent = legalNote(vlt, win);
    legal.className = 'tg-legal ' + (legalFor(vlt, win) ? 'ok' : 'bad');
    useBtn.disabled = !legalFor(vlt, win);
  }

  function reset() {
    win = WINDOWS[Math.random() * WINDOWS.length | 0];                              // a different real window each play
    start = MIN + (Math.random() * 55 | 0);                                         // a different starting shade each play
    viewImg.src = win.src; viewImg.alt = `${win.label} of a car, shown with the film's shade over the glass`;
    shadeEl.style.clipPath = clipOf(win);
    tagEl.textContent = `${win.label}: Florida minimum ${win.limit}%`;
    $('squeegee-game').innerHTML = '';
    if (sg) { sg.destroy(); sg = null; }
    applyShade(start);
    setStage(0);
  }

  function fillPayoff() {
    afterImg.src = win.src; afterImg.alt = `${win.label} with the film fitted`;
    afterShade.style.clipPath = clipOf(win);
    afterShade.style.opacity = (1 - vlt / 100).toFixed(2);
    afterOut.textContent = vlt;
  }

  function setStage(i) {
    stage = i;
    root.dataset.stage = i;
    root.dataset.progress = Math.round(i / 3 * 100);
    panes.forEach((p, k) => p.classList.toggle('on', k === Math.min(i, 2)));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    done.hidden = i < 3; skip.hidden = i >= 3;
    if (i === 1) startSqueegee();
    if (i >= 2) { fillPayoff(); needle.classList.toggle('cool', i === 3); }
    if (i === 3) { done.querySelector('h3').setAttribute('tabindex', '-1'); if (!reduce) done.animate([{ opacity: 0, transform: 'translateY(16px)' }, { opacity: 1, transform: 'none' }], { duration: 600, easing: 'cubic-bezier(.2,.8,.2,1)' }); }
  }

  /* Step 2: bubbles and haze over the tinted glass; the squeegee pushes them out (ServiceGame erase, strength .3). */
  function bubbleFill(c, W, H, m) {
    const o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
    g.fillStyle = 'rgba(232,240,245,.42)'; g.fillRect(0, 0, W, H);                  // film haze
    g.globalAlpha = .8; g.drawImage(settle(randomSheet(bubbleImg, W, H, maskBox(m)), m), 0, 0); g.globalAlpha = 1; // real bubble photo, random each play, lit by the glass
    g.globalCompositeOperation = 'destination-in'; g.drawImage(m, 0, 0);
    c.drawImage(o, 0, 0);
  }
  function startSqueegee() {
    const host = $('squeegee-game');
    if (!loaded) { host.innerHTML = '<p>The window photos are still loading. Use "Skip to the result" below if this does not start.</p>'; return; }
    host.innerHTML = '';
    const maskCanvas = document.createElement('canvas'); maskCanvas.width = 800; maskCanvas.height = 600;
    polygonMask(win.poly)(maskCanvas.getContext('2d'));
    const v = vlt;
    try {
      sg = ServiceGame({ root: host, label: 'Window glass: squeegee the bubbles out', W: 800, H: 600, reduce,
        drawBase: c => {                                                            // the photo, with the chosen shade on the glass only
          c.drawImage(win.img, 0, 0, 800, 600);
          const t = document.createElement('canvas'); t.width = 800; t.height = 600; const g = t.getContext('2d');
          g.fillStyle = `rgba(14,20,26,${(1 - v / 100).toFixed(2)})`; g.fillRect(0, 0, 800, 600);
          g.globalCompositeOperation = 'destination-in'; g.drawImage(maskCanvas, 0, 0); c.drawImage(t, 0, 0); },
        drawMask: polygonMask(win.poly),
        stages: [{ name: 'Squeegee the bubbles out', hint: 'Drag the squeegee across the glass to push the bubbles out. Arrow keys work too.', mode: 'erase', radius: 34, goal: .9, strength: .3, fill: bubbleFill }],
        doneText: 'Film down. No bubbles left under the glass.',
        onDone: () => setTimeout(() => { if (stage === 1) setStage(2); }, reduce ? 0 : 700) });
    } catch (e) {
      console.error(e); host.innerHTML = '<p>The squeegee step could not load. Use "Skip to the result" below.</p>';
    }
  }

  /* Step 1 controls */
  range.addEventListener('input', e => applyShade(+e.target.value));
  useBtn.addEventListener('click', () => { if (legalFor(vlt, win) && stage === 0) setStage(1); });
  doBtn.addEventListener('click', () => { if (stage !== 0) return; applyShade(win.limit + 10); setStage(1); });
  cabinBtn.addEventListener('click', () => { if (stage !== 2) return; setStage(3); });

  /* Skip works at any point, even before the photos or the squeegee have loaded */
  skip.addEventListener('click', () => {
    if (sg) { sg.destroy(); sg = null; }
    $('squeegee-game').innerHTML = '';
    if (!legalFor(vlt, win)) applyShade(win.limit + 10);
    setStage(3);
    done.querySelector('h3').focus({ preventScroll: true });
  });
  again.addEventListener('click', reset);

  reset();
})();
