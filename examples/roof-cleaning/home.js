/* Home page: the magnifier over the stain, the scroll-linked "how the streak gets there" rail, and the lift-the-streaks game.
   GSAP and Lenis come from vendor/. Reduced motion gets the same content with no travel or tweens. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  gsap.registerPlugin(ScrollTrigger);
  if (!reduce) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* headline: split into words, which rise in once */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .06, delay: .15 });
  });

  /* ===== signature: the magnifier. It starts over the whole photo and zooms onto the stain. ===== */
  const sp = document.getElementById('specimen');
  if (sp) {
    const ph = sp.querySelector('img'), lens = sp.querySelector('.lens'), view = lens.querySelector('.lens-view');
    const zv = document.getElementById('zoomVal'), find = document.getElementById('findStain');
    const STAIN = { x: .44, y: .62 };             /* the dark stained patch on the left slope */
    const OBJ = { x: .4, y: .6 };                 /* object-position used in style.css */
    const st = { x: STAIN.x, y: STAIN.y, z: 3 };
    let drag = false;

    /* the lens shows the same photo, magnified about its own centre; the photo is cover-fitted, so we match that */
    const place = () => {
      const W = ph.clientWidth, H = ph.clientHeight, nw = ph.naturalWidth, nh = ph.naturalHeight;
      if (!W || !H || !nw) return;
      const s = Math.max(W / nw, H / nh), dw = nw * s, dh = nh * s, ox = (W - dw) * OBJ.x, oy = (H - dh) * OBJ.y;
      const r = lens.offsetWidth / 2, x = clamp(st.x * W, r, W - r), y = clamp(st.y * H, r, H - r);
      st.x = x / W; st.y = y / H;
      lens.style.transform = `translate(${x - r}px,${y - r}px)`;
      view.style.backgroundSize = `${dw * st.z}px ${dh * st.z}px`;
      view.style.backgroundPosition = `${r + (ox - x) * st.z}px ${r + (oy - y) * st.z}px`;
      zv.textContent = st.z.toFixed(1);
    };
    const fromPointer = e => { const r = ph.getBoundingClientRect(); st.x = (e.clientX - r.left) / ph.clientWidth; st.y = (e.clientY - r.top) / ph.clientHeight; place(); };

    sp.addEventListener('pointerenter', () => lens.classList.add('on'));
    sp.addEventListener('pointermove', e => { if (e.pointerType === 'mouse' || drag) fromPointer(e); });
    sp.addEventListener('pointerdown', e => { if (e.target.closest('button')) return; /* the button keeps its click */ drag = true; lens.classList.add('on'); fromPointer(e); try { sp.setPointerCapture(e.pointerId); } catch (_) {} });
    const up = () => { drag = false; };
    sp.addEventListener('pointerup', up); sp.addEventListener('pointercancel', up);
    sp.addEventListener('focus', () => lens.classList.add('on'));

    /* keyboard: arrows move the lens (shift for bigger steps), plus and minus zoom, Home returns to the stain */
    sp.addEventListener('keydown', e => {
      const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
      if (d) { e.preventDefault(); const k = e.shiftKey ? .06 : .02; st.x = clamp(st.x + d[0] * k, 0, 1); st.y = clamp(st.y + d[1] * k, 0, 1); place(); }
      else if (e.key === '+' || e.key === '=') { e.preventDefault(); st.z = Math.min(4, st.z + .5); place(); }
      else if (e.key === '-') { e.preventDefault(); st.z = Math.max(1.5, st.z - .5); place(); }
      else if (e.key === 'Home') { e.preventDefault(); back(); }
    });

    const back = () => {
      if (reduce) { Object.assign(st, { x: STAIN.x, y: STAIN.y, z: 3 }); return place(); }
      gsap.to(st, { x: STAIN.x, y: STAIN.y, z: 3, duration: 1.1, ease: 'power3.inOut', onUpdate: place });
    };
    find.addEventListener('click', back);
    ph.addEventListener('load', place); ph.draggable = false;
    ph.addEventListener('dragstart', e => e.preventDefault());
    new ResizeObserver(place).observe(ph);
    addEventListener('resize', place);
    place();

    /* the intro: once the photo is on screen, the lens zooms from the whole roof down onto the stain */
    ScrollTrigger.create({ trigger: sp, start: 'top 80%', once: true, onEnter: () => {
      lens.classList.add('on');
      if (reduce) return;
      Object.assign(st, { x: .5, y: .5, z: 1 }); place();
      gsap.to(st, { x: STAIN.x, y: STAIN.y, z: 3, duration: 2.4, ease: 'power3.inOut', onUpdate: place });
    } });
    if (reduce) lens.classList.add('on');
  }

  /* ===== how the streak gets there: the rail fills with scroll, each step lights as it reaches the middle ===== */
  const steps = [...document.querySelectorAll('.spread-step')], rail = document.getElementById('spreadRail');
  const fill = rail && rail.querySelector('.spread-fill');
  if (reduce) { steps.forEach(s => s.classList.add('on')); if (fill) fill.style.transform = 'scaleY(1)'; }
  else if (rail) {
    gsap.fromTo(fill, { scaleY: 0 }, { scaleY: 1, ease: 'none', scrollTrigger: { trigger: rail, start: 'top 70%', end: 'bottom 75%', scrub: true } });
    steps.forEach(s => ScrollTrigger.create({ trigger: s, start: 'top 62%', onEnter: () => s.classList.add('on'), onLeaveBack: () => s.classList.remove('on') }));
  }

  /* ===== lift the streaks: the business's real steps on the roof photo ===== */
  const gameRoot = document.getElementById('roof-game');
  if (gameRoot) {
    const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
    const assets = Promise.all(['img/roof.jpg', 'img/roof-mask.png', 'img/streaks.webp', 'img/foam.webp'].map(load));

    /* streak layer: a real photo of dark stains on a shingle roof, a random window, flip and offset each play, lit by the roof's own light */
    function streakFill(img) { return (c, W, H, m) => {
      c.drawImage(settle(randomSheet(img, W, H, maskBox(m), false), m), 0, 0);
      c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over'; }; }

    let started = false;
    const end = document.getElementById('liftEnd');
    function startRoofGame() {
      if (started) return; started = true;
      assets.then(([roof, mask, streaks, foam]) => {
        ServiceGame({ root: gameRoot, label: 'Roof game: lift the black streaks, soft-wash the cleaner on, then rinse with water only', W: 800, H: 423, reduce,
          doneText: 'Roof clean. Streaks lifted and rinsed with water.',
          drawBase: photoBase(roof), drawMask: imageMask(mask),
          stages: [
            { name: 'Lift the streaks', hint: 'Lift the black streaks: drag across the stained shingles.', mode: 'erase', radius: 36, goal: .85, strength: .5, fill: streakFill(streaks) },
            { name: 'Soft-wash the cleaner', carryTo: 2, hint: 'Lay the cleaner on at low pressure: drag across the roof.', mode: 'paint', radius: 40, goal: .6, paint: foamPainter(foam) },
            { name: 'Gentle rinse', hint: 'Rinse with water only, from the ridge down: drag across the roof.', mode: 'erase', radius: 34, goal: .85, rinse: true, strength: .55, fill: () => {} /* holds the cleaner you laid on */ },
          ],
          onDone: () => { if (end) { end.hidden = false; if (!reduce) gsap.from(end, { opacity: 0, y: 16, duration: .6, ease: 'power3.out' }); } } });
        ScrollTrigger.refresh();
      }).catch(e => { console.error(e); gameRoot.innerHTML = '<p>The roof game could not load. Use the estimate button below.</p>'; });
    }
    /* lazy start: the game loads when it nears the screen */
    ScrollTrigger.create({ trigger: gameRoot, start: 'top 110%', once: true, onEnter: startRoofGame });
  }
  addEventListener('load', () => ScrollTrigger.refresh());
})();
