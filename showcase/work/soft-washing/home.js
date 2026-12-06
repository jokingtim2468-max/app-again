/* Home page motion (GSAP + Lenis, bundled in vendor/) and the "Wash the stucco" game (service-game.js). */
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

  /* hook: each line settles to full ink as it reaches the middle of the screen */
  document.querySelectorAll('[data-lines] span').forEach(s => ScrollTrigger.create({ trigger: s, start: 'top 70%', onEnter: () => s.classList.add('lit'), onLeaveBack: () => s.classList.remove('lit') }));

  /* pinned steps: photos swap as the visitor scrolls through the wash */
  const pin = document.querySelector('.pin'), steps = gsap.utils.toArray('.pin .pstep'), photos = gsap.utils.toArray('.pin-photos img');
  const showPhoto = i => photos.forEach((p, k) => p.classList.toggle('on', k === i));
  ScrollTrigger.matchMedia({
    '(min-width: 861px)': () => {
      if (reduce) return;
      pin.classList.add('pinned');
      const act = i => { steps.forEach((s, k) => s.classList.toggle('on', k === i)); showPhoto(i); }; act(0);
      ScrollTrigger.create({ trigger: pin, start: 'top top', end: '+=' + steps.length * 60 + '%', pin: true,
        onUpdate: s => act(Math.min(steps.length - 1, Math.floor(s.progress * steps.length))) });
      gsap.to('.hero>img', { yPercent: 12, ease: 'none', scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: true } });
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

  /* ===== Wash the stucco: erase the mildew -> spray the cleaning foam -> rinse it off ===== */
  const wash = document.getElementById('wash'); if (!wash) return;
  const root = document.getElementById('service-game'), done = wash.querySelector('.wash-done'), skip = wash.querySelector('.fx-skip');
  const outerSteps = document.querySelectorAll('.wash-steps li');

  /* Mildew: a random window of the real growth photo, cut into random blotches (count, size and place differ every play),
     lit by the wall's own light so it sits on the stucco rather than floating over it. */
  function mildewFill(img) { return (c, W, H, m) => {
    const box = maskBox(m);
    const blot = document.createElement('canvas'); blot.width = W; blot.height = H; const bg = blot.getContext('2d');
    const n = 90 + (Math.random() * 60 | 0);
    for (let i = 0; i < n; i++) { const x = box[0] + Math.random() * box[2], y = box[1] + Math.random() * box[3], r = 10 + Math.random() * 36;
      const g = bg.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, 'rgba(0,0,0,1)'); g.addColorStop(.7, 'rgba(0,0,0,.8)'); g.addColorStop(1, 'rgba(0,0,0,0)');
      bg.fillStyle = g; bg.fillRect(x - r, y - r, r * 2, r * 2); }
    bg.globalCompositeOperation = 'destination-in'; bg.drawImage(m, 0, 0);
    const o = document.createElement('canvas'); o.width = W; o.height = H; const og = o.getContext('2d');
    og.drawImage(settle(randomSheet(img, W, H, box), m), 0, 0);
    og.globalCompositeOperation = 'destination-in'; og.drawImage(blot, 0, 0);
    c.drawImage(o, 0, 0);
  }; }

  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  let engine = null, started = false;

  const mirrorSteps = inner => { const lis = inner.querySelectorAll('li'); outerSteps.forEach((li, i) => li.className = lis[i] ? lis[i].className : ''); };
  const finish = () => {                                         // called by the engine once the last stage is done
    const stage = root.querySelector('.sg-stage'); stage.dataset.stage = 3; stage.dataset.progress = 100;
    skip.hidden = true; done.hidden = false; root.querySelector('.sg-do').hidden = true;   // the page's own Play again replaces the engine's button
    if (!reduce) gsap.from(done, { opacity: 0, y: 20, duration: .6, ease: 'power3.out' });
    done.querySelector('.btn').focus({ preventScroll: true });
  };

  function startGame() {
    if (started) return; started = true;
    Promise.all(['img/wall.jpg', 'img/wall-mask.png', 'img/mildew.jpg', 'img/foam-detail.webp'].map(load))
      .then(([wall, mask, mildew, foam]) => {
        engine = ServiceGame({ root, label: 'Stucco wall: drag across the mildew to wash it off', W: 800, H: 600, reduce,
          drawBase: photoBase(wall), drawMask: imageMask(mask),
          stages: [
            { name: 'Erase the mildew', hint: 'Wipe the green and black mildew off the stucco: drag across the wall.', mode: 'erase', radius: 34, goal: .9, strength: .3,
              fill: mildewFill(mildew) },
            { name: 'Cleaner foam', carryTo: 2, hint: 'Spray the cleaning foam on: drag across the wall so it covers the stucco.', mode: 'paint', radius: 40, goal: .6,
              paint: foamPainter(foam) },
            { name: 'Rinse it off', hint: 'Rinse the foam down the wall with low-pressure water. Keep the spray moving.', mode: 'erase', radius: 34, goal: .9, rinse: true, strength: .55,
              fill: () => {} /* holds the foam sprayed in the last step */ }
          ],
          doneText: 'Clean wall. The stucco is back to its own colour.',
          onDone: finish });
        const inner = root.querySelector('.sg-steps');
        new MutationObserver(() => mirrorSteps(inner)).observe(inner, { attributes: true, subtree: true, attributeFilter: ['class'] });
        mirrorSteps(inner);
        root.querySelector('.sg-do').addEventListener('click', () => setTimeout(() => {          // "Play again" restarts: hide the CTA again
          if (root.querySelector('.sg-do').textContent !== 'Play again') { done.hidden = true; skip.hidden = false; } }, 0));
        ScrollTrigger.refresh();
      })
      .catch(e => { console.error(e); root.innerHTML = '<p>The wash game could not load. Reload the page.</p>'; });
  }

  /* Skip to the result: the engine's own skip is hidden on this page, so press it from here */
  skip.addEventListener('click', () => { const real = root.querySelector('.sg-ui .sg-skip'); if (real) real.click(); });   // no-op if pressed before the game has loaded
  document.getElementById('again').addEventListener('click', () => { done.hidden = true; skip.hidden = false; root.querySelector('.sg-do').hidden = false; engine && engine.restart(); });

  new IntersectionObserver((es, io) => { if (es.some(e => e.isIntersecting)) { io.disconnect(); startGame(); } }, { threshold: .35 }).observe(wash);
  addEventListener('load', () => ScrollTrigger.refresh());
})();
