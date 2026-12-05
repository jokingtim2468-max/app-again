document.documentElement.classList.add('js');
gsap.registerPlugin(ScrollTrigger);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const desktop = matchMedia('(min-width: 800px)').matches;

if (!reduce) {
  const lenis = new Lenis({ lerp: 0.1 });
  lenis.on('scroll', ScrollTrigger.update);
  gsap.ticker.add(t => lenis.raf(t * 1000));
  gsap.ticker.lagSmoothing(0);
}

// Split + animate hero heading
document.querySelectorAll('[data-split]').forEach(el => {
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

  if (desktop) {
    const track = document.querySelector('.h-track');
    gsap.to(track, { x: () => -(track.scrollWidth - innerWidth), ease: 'none',
      scrollTrigger: { trigger: '.h-wrap', pin: true, scrub: 1, invalidateOnRefresh: true,
        end: () => '+=' + (track.scrollWidth - innerWidth) } });
  }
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

// Spin wheel (demo prizes, honest weighted random)
(function wheel() {
  const prizes = [{ label: '10% off', w: 3 }, { label: 'Free shipping', w: 3 }, { label: '15% off', w: 2 },
    { label: 'Try again', w: 3 }, { label: '25% off', w: 1 }, { label: 'Free gift', w: 1 }];
  const colors = ['#ff5a36', '#ffd23f', '#3bceac', '#0ead69', '#540d6e', '#ee4266'];
  const cv = document.getElementById('wheel'); if (!cv) return;
  const cx = cv.getContext('2d'), seg = 2 * Math.PI / prizes.length, out = document.getElementById('wheel-result');
  let rot = 0;
  function draw() {
    cx.clearRect(0, 0, 400, 400); cx.save(); cx.translate(200, 200); cx.rotate(rot);
    prizes.forEach((p, i) => {
      cx.beginPath(); cx.moveTo(0, 0); cx.arc(0, 0, 185, i * seg, (i + 1) * seg); cx.fillStyle = colors[i]; cx.fill();
      cx.save(); cx.rotate(i * seg + seg / 2); cx.fillStyle = '#fff'; cx.font = 'bold 18px system-ui'; cx.textAlign = 'right';
      cx.fillText(p.label, 168, 6); cx.restore();
    });
    cx.restore(); cx.beginPath(); cx.moveTo(360, 200); cx.lineTo(395, 186); cx.lineTo(395, 214); cx.fillStyle = '#f4f1ea'; cx.fill();
  }
  const pick = () => { let r = Math.random() * prizes.reduce((s, p) => s + p.w, 0); return prizes.findIndex(p => (r -= p.w) < 0); };
  document.getElementById('spin').addEventListener('click', e => {
    const last = +localStorage.getItem('wheelSpunAt');
    if (Date.now() - last < 864e5) { out.textContent = 'You already spun today — come back tomorrow!'; return; }
    e.currentTarget.disabled = true; const i = pick();
    const tau = Math.PI * 2, finalAngle = -(i * seg + seg / 2);
    const end = rot - (rot % tau) + 8 * tau + ((finalAngle % tau) + tau) % tau;
    const o = { r: rot };
    gsap.to(o, { r: end, duration: reduce ? .01 : 4.5, ease: 'power4.out', onUpdate: () => { rot = o.r; draw(); },
      onComplete: () => { localStorage.setItem('wheelSpunAt', Date.now()); out.textContent = `You won: ${prizes[i].label}!`; } });
  });
  draw();
})();

addEventListener('load', () => ScrollTrigger.refresh());
