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

  /* phones: the sticky call bar steps aside while the game is on screen */
  const play = document.getElementById('play');
  if (play) new IntersectionObserver(es => es.forEach(e => document.body.classList.toggle('in-game', e.isIntersecting)), { rootMargin: '-20% 0px -20% 0px' }).observe(play);

  /* ===== Clear the garage: sort the items -> load the truck -> sweep the floor ===== */
  const fx = document.getElementById('jr'); if (!fx) return;
  const panes = fx.querySelectorAll('.fx-pane'), lis = document.querySelectorAll('.fx-steps li');
  const done = fx.querySelector('.fx-done'), skip = fx.querySelector('.fx-skip');
  const hint = fx.querySelector('[data-pane="0"] .fx-hint'), dotsEl = document.getElementById('dots'), listEl = document.getElementById('sortlist');
  const tray = document.getElementById('tray'), selname = document.getElementById('selname');
  const bedEl = document.getElementById('bed'), loadEl = document.getElementById('loadlist'), meter = document.getElementById('meter');
  const ld = document.getElementById('ld'), clock = document.getElementById('clock');
  const BIN = { donate: 'Donate', recycle: 'Recycle', haul: 'Haul away' };
  /* each item sits at a fixed spot on the real garage photo (x, y in % of the image); bin = the right answer */
  const ITEMS = {
    tote:      { name: 'Clear tote of clothes',      bin: 'donate',  x: 38, y: 66, why: 'Clothes in good shape go to a donation drop-off.' },
    frame:     { name: 'Wood picture frame',         bin: 'donate',  x: 56, y: 38, why: 'Frames in good shape sell or go to a donation drop-off.' },
    wicker:    { name: 'Wicker basket with decor',   bin: 'donate',  x: 68, y: 50, why: 'Decor in good shape goes to a donation drop-off.' },
    mesh:      { name: 'Wire mesh basket',           bin: 'recycle', x: 46, y: 84, why: 'Metal goes to scrap recycling, not the landfill.' },
    wire:      { name: 'Black wire basket',          bin: 'recycle', x: 30, y: 86, why: 'Metal goes to scrap recycling.' },
    cardboard: { name: 'Stack of cardboard boxes',   bin: 'recycle', x: 6,  y: 80, why: 'Flatten the boxes and recycle the cardboard.' },
    chair:     { name: "Kids' plastic potty chair",  bin: 'haul',    x: 14, y: 62, why: 'Worn plastic that no charity will take goes on the truck.', vol: 0.4 },
    duffel:    { name: 'Old duffel bag',             bin: 'haul',    x: 45, y: 48, why: 'A worn-out bag with no resale value goes on the truck.', vol: 0.6 }
  };
  /* the sweep mask: the empty floor of the shed photo, in the game's 800 x 533 pixels */
  const FLOOR = [[0,440],[100,398],[250,332],[300,302],[560,302],[585,348],[640,352],[755,384],[800,410],[800,533],[0,533]];
  const pick = (arr, n) => { const a = arr.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.random() * (i + 1) | 0; [a[i], a[j]] = [a[j], a[i]]; } return a.slice(0, n); };

  let stage = 0, items = [], dots = [], sorted = new Set(), selected = null, loaded = new Set(), sweep = null, mudImg, grimeImg, emptyImg;
  let t0 = 0, clockT = 0;
  const haulIdx = () => items.map((k, i) => ITEMS[k].bin === 'haul' ? i : -1).filter(i => i >= 0);
  const setProgress = p => { fx.dataset.progress = Math.round(p); };

  const setStage = i => {
    stage = i; fx.dataset.stage = i; fx.dataset.progress = 0;
    panes.forEach((p, k) => p.classList.toggle('on', k === i));
    lis.forEach((li, k) => li.className = k < i ? 'done' : k === i ? 'now' : '');
    done.hidden = i < 3; skip.hidden = i >= 3;
    if (i === 1) startLoad();
    if (i === 2) startSweep();
    if (i === 3) {
      clearInterval(clockT); setProgress(100);
      if (!matchMedia('(prefers-reduced-motion: reduce)').matches) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' });
      done.querySelector('.btn').focus({ preventScroll: true });
    }
  };

  /* ---- step 1: sort ---- */
  const drawSort = () => {
    dotsEl.innerHTML = ''; listEl.innerHTML = ''; dots = [];
    items.forEach((k, i) => {
      const it = ITEMS[k], b = document.createElement('button');
      b.type = 'button'; b.className = 'dot'; b.textContent = i + 1;
      b.style.left = it.x + '%'; b.style.top = it.y + '%';
      b.setAttribute('aria-label', `Item ${i + 1}: ${it.name}`);
      b.addEventListener('click', () => select(i));
      dotsEl.append(b); dots.push(b);
      const li = document.createElement('li'); li.innerHTML = `<span>${it.name}</span><small></small>`; listEl.append(li);
    });
  };
  const select = i => {
    if (stage !== 0 || sorted.has(i)) return;
    selected = i; dots.forEach((d, k) => d.classList.toggle('on', k === i));
    selname.textContent = ITEMS[items[i]].name; tray.hidden = false;
    hint.textContent = `Item ${i + 1} selected. Choose a bin.`;
    if (!matchMedia('(hover:none)').matches) tray.querySelector('button').focus({ preventScroll: true });
  };
  const sortTo = bin => {
    if (selected === null) return;
    const i = selected, it = ITEMS[items[i]];
    if (bin === it.bin) {
      sorted.add(i); dots[i].classList.remove('on'); dots[i].classList.add('ok'); dots[i].textContent = '✓';
      dots[i].setAttribute('aria-label', `Item ${i + 1}: ${it.name}, ${BIN[bin]}`);
      listEl.children[i].classList.add('ok'); listEl.children[i].querySelector('small').textContent = BIN[bin];
      hint.textContent = `${BIN[bin]}. ${it.why}`;
      selected = null; tray.hidden = true; setProgress(sorted.size / items.length * 100);
      if (sorted.size === items.length) { setTimeout(() => stage === 0 && setStage(1), 1100); }
    } else {
      dots[i].classList.remove('shake'); void dots[i].offsetWidth; dots[i].classList.add('shake');
      hint.textContent = `Not ${BIN[bin].toLowerCase()}. ${it.why}`;
    }
  };
  tray.querySelectorAll('[data-bin]').forEach(b => b.addEventListener('click', () => sortTo(b.dataset.bin)));

  /* ---- step 2: load the haul items ---- */
  const fmt = ms => { const s = Math.floor(ms / 1000); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
  const drawLoad = () => {
    bedEl.innerHTML = '<span class="empty">Empty bed</span>'; loadEl.innerHTML = ''; loaded = new Set();
    haulIdx().forEach(i => {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'chip';
      b.textContent = ITEMS[items[i]].name; b.dataset.i = i;
      b.addEventListener('click', () => loadItem(i, b));
      loadEl.append(b);
    });
    ld.textContent = 0; meter.style.transform = 'scaleX(0)'; clock.textContent = '0:00';
  };
  const startLoad = () => {
    drawLoad(); t0 = Date.now(); clearInterval(clockT); clockT = setInterval(() => clock.textContent = fmt(Date.now() - t0), 250);
    const first = loadEl.querySelector('button'); if (first && !matchMedia('(hover:none)').matches) first.focus({ preventScroll: true });
  };
  const loadItem = (i, b) => {
    if (stage !== 1 || loaded.has(i)) return;
    loaded.add(i); b.disabled = true; b.classList.add('in');
    const span = document.createElement('span'); span.className = 'piece'; span.textContent = ITEMS[items[i]].name;
    const empty = bedEl.querySelector('.empty'); if (empty) empty.remove(); bedEl.append(span);
    const ids = haulIdx(), p = loaded.size / ids.length * 100;
    ld.textContent = Math.round(p); meter.style.transform = `scaleX(${p / 100})`; setProgress(p);
    if (loaded.size === ids.length) { clearInterval(clockT); clock.textContent = fmt(Date.now() - t0); setTimeout(() => stage === 1 && setStage(2), 900); }
  };

  /* ---- step 3: sweep the floor (real shed photo, real grit texture) ---- */
  const startSweep = () => {
    if (sweep) return; sweep = true;
    imgs.then(() => ServiceGame({ root: document.getElementById('service-game'), label: 'Empty garage floor: drag across it to sweep up the grit', W: 800, H: 533, reduce,
      drawBase: photoBase(emptyImg), drawMask: polygonMask(FLOOR),
      stages: [{ name: 'Sweep the floor', icon: '•', hint: 'Drag across the floor to sweep up the grit and dust.', mode: 'erase', radius: 36, goal: .85, strength: .45,
        fill: grimeFill([grimeImg], mudImg) }],
      doneText: 'Floor swept. The garage is empty.',
      onDone: () => setTimeout(() => stage === 2 && setStage(3), 700) }))
      .then(() => { const st = fx.querySelector('.sg-stage'); new MutationObserver(() => fx.dataset.progress = st.dataset.progress || 0).observe(st, { attributes: true }); ScrollTrigger.refresh(); })
      .catch(e => { console.error(e); document.getElementById('service-game').innerHTML = '<p>The sweep step could not load. Use "Skip to the result" below.</p>'; });
  };

  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const imgs = Promise.all(['img/junk-empty-garage.jpg', 'img/mud.webp', 'img/grime-1.webp'].map(load))
    .then(([e, mu, g]) => { emptyImg = e; mudImg = mu; grimeImg = g; });

  /* a new random garage each play: two haul items always, three to donate or recycle, in a random order */
  const reset = () => {
    items = pick(['tote', 'frame', 'wicker', 'mesh', 'wire', 'cardboard'], 3).concat(['chair', 'duffel']);
    items = pick(items, items.length);
    sorted = new Set(); selected = null; tray.hidden = true; sweep = null;
    document.getElementById('service-game').innerHTML = '';
    drawSort(); drawLoad(); setStage(0); setProgress(0);
    hint.textContent = 'Tap a numbered item, then choose where it goes.';
  };
  skip.addEventListener('click', () => { clearInterval(clockT); setStage(3); });
  document.getElementById('again').addEventListener('click', reset);
  reset();
  addEventListener('load', () => ScrollTrigger.refresh());
})();
