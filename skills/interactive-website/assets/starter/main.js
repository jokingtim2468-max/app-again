document.documentElement.classList.add('js');
gsap.registerPlugin(ScrollTrigger);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

if (!reduce) {
  const lenis = new Lenis({ lerp: 0.1 });
  lenis.on('scroll', ScrollTrigger.update);
  gsap.ticker.add(t => lenis.raf(t * 1000));
  gsap.ticker.lagSmoothing(0);
}

// Split + animate hero heading
document.querySelectorAll('[data-split]').forEach(el => {
  el.setAttribute('aria-label', el.textContent.trim());
  el.innerHTML = el.textContent.trim().split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
  if (!reduce) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .06, delay: .2 });
});

// Reveal
ScrollTrigger.batch('[data-reveal]', { start: 'top 88%', once: true,
  onEnter: els => gsap.to(els, { opacity: 1, y: 0, duration: .9, ease: 'power3.out', stagger: .08 }) });

// Progress bar
gsap.to('.progress', { scaleX: 1, ease: 'none', scrollTrigger: { start: 0, end: 'max', scrub: .3 } });

if (!reduce) {
  gsap.utils.toArray('[data-speed]').forEach(el => gsap.to(el, { yPercent: -20 * +el.dataset.speed, ease: 'none',
    scrollTrigger: { trigger: el.closest('section'), scrub: true } }));

  // Pinned steps
  const steps = gsap.utils.toArray('.pin .step');
  gsap.set(steps.slice(1), { opacity: 0, y: 60 });
  const tl = gsap.timeline({ scrollTrigger: { trigger: '.pin', start: 'top top', end: '+=' + steps.length * 100 + '%', scrub: 1, pin: true } });
  steps.slice(1).forEach((s, i) => tl.to(steps[i], { opacity: 0, y: -60 }).to(s, { opacity: 1, y: 0 }, '<'));

  ScrollTrigger.matchMedia({ '(min-width: 800px)': () => {
    const track = document.querySelector('.h-track');
    gsap.to(track, { x: () => -(track.scrollWidth - innerWidth), ease: 'none',
      scrollTrigger: { trigger: '.h-wrap', pin: true, scrub: 1, invalidateOnRefresh: true,
        end: () => '+=' + (track.scrollWidth - innerWidth) } });
  } });
}

// Counters
document.querySelectorAll('[data-count]').forEach(el => {
  const o = { v: 0 };
  gsap.to(o, { v: +el.dataset.count, duration: reduce ? 0 : 2, ease: 'power2.out',
    scrollTrigger: { trigger: el, start: 'top 90%', once: true },
    onUpdate: () => el.textContent = Math.round(o.v).toLocaleString() });
});

// Magnetic buttons
if (matchMedia('(hover:hover)').matches && !reduce) document.querySelectorAll('.magnetic').forEach(b => {
  b.addEventListener('mousemove', e => { const r = b.getBoundingClientRect();
    gsap.to(b, { x: (e.clientX - r.left - r.width / 2) * .3, y: (e.clientY - r.top - r.height / 2) * .3, duration: .3 }); });
  b.addEventListener('mouseleave', () => gsap.to(b, { x: 0, y: 0, duration: .6, ease: 'elastic.out(1,.4)' }));
});

// Business game (car detailer example). Swap the photo, its mask PNG and detailerStages for another business.
(function () {
  const el = document.getElementById('service-game'); if (!el) return;
  new IntersectionObserver((es, o) => { if (!es[0].isIntersecting) return; o.disconnect();
    const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
    Promise.all([load('img/car.jpg'), load('img/car-mask.png'), load('img/foam-detail.webp'), load('img/mud.webp'), load('img/grime-1.webp')]).then(([img, mask, f1, mud, g1]) => ServiceGame({ root: el, label: 'Car you can clean by dragging across it', stages: detailerStages([f1], mud, [g1]), reduce, W: 800, H: 600,
      drawBase: photoBase(img), drawMask: imageMask(mask),
      doneText: 'Showroom shine! That is what every detail looks like.',
      onDone: () => { const cta = document.querySelector('.sg-cta'); cta.hidden = false;
        gsap.from(cta, { scale: .6, opacity: 0, duration: .6, ease: 'back.out(2)' }); } })).then(() => ScrollTrigger.refresh())
      .catch(err => { console.error(err); el.innerHTML = '<p>The game could not load. Please refresh the page.</p>'; });
  }, { rootMargin: '200px' }).observe(el);
})();

addEventListener('load', () => ScrollTrigger.refresh());
