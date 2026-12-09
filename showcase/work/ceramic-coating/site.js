/* ===== Per-client config: the only block to edit for a new business ===== */
const BIZ = {
  name: "Gulf Glaze Coatings",
  city: "Miami",
  area: "Miami, Coral Gables, Doral and the Keys",
  phone: "(555) 555-0131",
  hours: "Mon to Sat, 8 am to 6 pm.",
  demoNote: "Sample site made by Gulfside Studio."
};

(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const tel = BIZ.phone.replace(/\D/g, "");
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));

  /* fill the business details from BIZ */
  document.querySelectorAll('[data-biz]').forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll('[data-biz-tel]').forEach(e => e.textContent = BIZ.phone);
  document.querySelectorAll('[data-tel]').forEach(e => e.href = 'tel:+1' + tel);
  document.querySelectorAll('[data-call]').forEach(e => e.textContent = 'Call ' + BIZ.phone);
  document.title = document.title.replace('{biz}', BIZ.name);

  /* top bar: solid, with a thin progress line and a menu on phones */
  const top = document.getElementById('top'), menu = top.querySelector('.menu'), prog = top.querySelector('.prog');
  menu.addEventListener('click', () => { const o = top.classList.toggle('open'); menu.setAttribute('aria-expanded', o); menu.textContent = o ? 'Close' : 'Menu'; });
  const onScroll = () => {
    const max = document.documentElement.scrollHeight - innerHeight;
    prog.style.transform = `scaleX(${max > 0 ? clamp(scrollY / max) : 0})`;
  };
  addEventListener('scroll', onScroll, { passive: true }); onScroll();

  /* smooth scroll (Lenis) and GSAP only when motion is allowed */
  if (window.gsap && window.ScrollTrigger) gsap.registerPlugin(ScrollTrigger);
  if (!reduce && window.Lenis && window.gsap) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* headline: words rise in once */
  document.querySelectorAll('[data-split]').forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute('aria-label', txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(' ');
    if (!reduce && window.gsap) gsap.from(el.querySelectorAll('.w>span'), { yPercent: 110, duration: 1, ease: 'expo.out', stagger: .05, delay: .1 });
  });

  /* reveal on enter (CSS sets the start state only when JS runs) */
  const io = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    e.target.classList.add('in'); e.target.classList.add('on'); io.unobserve(e.target);
  }), { rootMargin: '0px 0px -8% 0px' });
  document.querySelectorAll('[data-rv], [data-bar]').forEach(el => io.observe(el));

  /* gloss meter: illustrative counter, final value shown without motion */
  const gl = document.querySelector('[data-gloss]');
  if (gl) {
    const target = +gl.dataset.gloss, o = { v: reduce ? target : 0 };
    const paint = () => { gl.firstChild.nodeValue = Math.round(o.v); };
    paint();
    if (!reduce && window.gsap) {
      const started = () => { gsap.to(o, { v: target, duration: 1.6, ease: 'power2.out', onUpdate: paint }); };
      started();
    }
  }

  /* hero: the water beads roll off as the panel scrolls away (scroll driven, no pinning) */
  const win = document.getElementById('window'), pile = document.getElementById('pile');
  const moveWorld = () => {
    if (win) { const r = win.getBoundingClientRect(); const p = clamp(-(r.top - 48) / Math.max(1, r.height * .85)); win.style.setProperty('--p', (p * p).toFixed(3)); }
    if (pile) { const r = pile.getBoundingClientRect(); pile.style.setProperty('--e', clamp((innerHeight * .95 - r.top) / (innerHeight * .6)).toFixed(3)); }
  };
  if (!reduce) { let tick = false; addEventListener('scroll', () => { if (!tick) { tick = true; requestAnimationFrame(() => { tick = false; moveWorld(); }); } }, { passive: true }); }
  if (pile && reduce) pile.style.setProperty('--e', 1);
  if (!reduce) moveWorld(); else { /* beads stay where they sit; layers stay exploded */ }

  /* booking form: validated on the page; the demo never sends anything */
  const form = document.getElementById('bookform');
  if (form) {
    form.addEventListener('submit', e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector('.err');
      const miss = [['name', 'your name'], ['phone', 'a phone number'], ['car', 'your car']].filter(([k]) => !String(f.get(k) || '').trim()).map(([, v]) => v);
      if (miss.length) { err.textContent = 'Please add ' + miss.join(' and ') + ' so we can reach you.'; return; }
      if (String(f.get('phone')).replace(/\D/g, '').length < 10) { err.textContent = 'That phone number looks short. Use 10 digits, area code first.'; return; }
      err.textContent = '';
      const ok = document.querySelector('.ok');
      ok.querySelector('[data-o=name]').textContent = f.get('name').trim().split(' ')[0];
      ok.querySelector('[data-o=what]').textContent = f.get('service');
      ok.classList.add('on'); form.hidden = true; ok.scrollIntoView({ block: 'center', behavior: reduce ? 'auto' : 'smooth' }); ok.focus?.();
    });
  }

  addEventListener('load', () => { if (window.ScrollTrigger) ScrollTrigger.refresh(); });
})();

/* ===== phone check: a short number gets a message right under the phone field ===== */
document.addEventListener("submit", e => {
  const tel = e.target.querySelector && e.target.querySelector('input[type="tel"]');
  if (!tel) return;
  const id = (tel.id || tel.name || "phone") + "-msg";
  let m = document.getElementById(id);
  if (!m) {
    m = document.createElement("p"); m.id = id; m.className = "field-msg"; m.setAttribute("aria-live", "polite");
    m.style.cssText = "margin:6px 0 0;font-size:16px;font-weight:600;grid-column:1/-1";
    const lab = tel.closest("label"); (lab || tel).insertAdjacentElement("afterend", m);
    tel.setAttribute("aria-describedby", ((tel.getAttribute("aria-describedby") || "") + " " + id).trim());
    tel.addEventListener("input", () => { if (tel.value.replace(/\D/g, "").length >= 10) { m.textContent = ""; tel.removeAttribute("aria-invalid"); } });
  }
  const n = tel.value.replace(/\D/g, "").length;
  if (n > 0 && n < 10) {
    e.preventDefault(); e.stopImmediatePropagation();
    m.textContent = "That phone number looks short. Use 10 digits, area code first.";
    tel.setAttribute("aria-invalid", "true"); tel.focus();
  } else { m.textContent = ""; tel.removeAttribute("aria-invalid"); }
}, true);
