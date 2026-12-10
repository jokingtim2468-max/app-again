/* field-level form errors: message inside the field's wrapper, aria-invalid + aria-describedby, cleared once fixed */
function setFieldErr(el, msg) {
  const id = (el.form && el.form.id ? el.form.id + "-" : "") + el.name + "-err", wrap = el.closest("label, .field") || el.parentElement;
  let m = document.getElementById(id);
  if (msg) {
    if (!m) { m = document.createElement("span"); m.id = id; m.className = "field-err"; wrap.appendChild(m); }
    m.textContent = msg; el.setAttribute("aria-invalid", "true"); el.setAttribute("aria-describedby", id);
  } else { if (m) m.remove(); el.removeAttribute("aria-invalid"); el.removeAttribute("aria-describedby"); }
}
function showFieldErrs(form, check) {
  const bad = check(); let first = null;
  form.querySelectorAll('[aria-invalid="true"]').forEach(el => { if (!bad[el.name]) setFieldErr(el, ""); });
  Object.keys(bad).forEach(k => { const el = form.elements[k]; if (el && el.name) { setFieldErr(el, bad[k]); first = first || el; } });
  if (!form.dataset.liveErr) {
    form.dataset.liveErr = "1";
    const re = e => { const el = e.target; if (el.getAttribute && el.getAttribute("aria-invalid") === "true") setFieldErr(el, check()[el.name] || ""); };
    form.addEventListener("input", re); form.addEventListener("change", re);
  }
  if (first) first.focus();
  return !!first;
}
/* Roadside Palm Mobile Repair: shared page code. The business details live in BIZ. */
const BIZ = {
  name: "Roadside Palm Mobile Repair",
  short: "Roadside Palm",
  city: "Gainesville",
  area: "Gainesville, Alachua County and Ocala",
  phone: "(555) 555-0135",
  hours: "Call for today's hours.",
  demoNote: "Sample site made by Gulfside Studio."
};

(() => {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const digits = BIZ.phone.replace(/\D/g, "");

  /* fill the business details and the call links */
  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => { e.href = "tel:" + digits; });
  document.querySelectorAll(".tb-tel").forEach(e => e.setAttribute("aria-label", "Call " + BIZ.phone));
  document.querySelectorAll("[data-call-label]").forEach(e => e.textContent = e.closest(".dock") ? "Call" : "Call " + BIZ.phone);

  /* solid top bar: reading progress along its bottom edge, menu drawer for narrow screens */
  const tb = document.querySelector(".tb"), menu = tb.querySelector(".tb-menu"), drawer = document.getElementById("tb-drawer"), prog = tb.querySelector(".tb-prog");
  menu.addEventListener("click", () => { const open = drawer.hidden; drawer.hidden = !open; menu.setAttribute("aria-expanded", String(open)); menu.textContent = open ? "Close" : "Menu"; });
  const onScroll = () => { const max = document.documentElement.scrollHeight - innerHeight; prog.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
  addEventListener("scroll", onScroll, { passive: true }); onScroll();

  /* gentle reveal for blocks below the fold (CSS shows them at once with reduced motion or without JS) */
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
    document.querySelectorAll(".rv").forEach(el => io.observe(el));
  }

  /* Lenis smooth scroll, synced to GSAP, only when motion is allowed */
  if (!reduce && typeof gsap !== "undefined" && typeof Lenis !== "undefined") {
    const lenis = new Lenis({ lerp: .1 });
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* the route: the van drives from the base to the driveway as the route scrolls past */
  const route = document.querySelector("[data-route]");
  if (route) {
    const road = route.querySelector(".rt-road"), done = route.querySelector("#rt-done"), van = route.querySelector("#rt-van");
    const L = road.getTotalLength(); done.style.strokeDasharray = `${L} ${L}`;
    const stops = [...document.querySelectorAll(".stops li")];
    /* Pose rules: the van turns with the road, but the side-view sprite never tilts more than 35deg from level.
       It mirrors (scale -1 1) only by horizontal direction; on near-vertical legs it keeps its last facing.
       The mirror eases over ~250ms. Near the end it levels out and parks upright, facing its last horizontal way. */
    const TILT = 35, FLIP_MS = 250;
    const dirAt = d => { const a = road.getPointAtLength(Math.max(0, d - 3)), b = road.getPointAtLength(Math.min(L, d + 3));
      const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy); return len > .01 ? { cos: dx / len, ang: Math.atan2(dy, dx) * 180 / Math.PI } : null; };
    const sideOf = (cos, keep) => cos < -.2 ? -1 : cos > .2 ? 1 : keep;
    /* first facing = first leg's horizontal direction; last facing = last horizontal leg's direction */
    const scanFacing = (from, to) => { const n = 200; for (let i = 0; i <= n; i++) { const r = dirAt(L * (from + (to - from) * i / n)); if (r && Math.abs(r.cos) > .2) return r.cos < 0 ? -1 : 1; } return 1; };
    const startFacing = scanFacing(0, 1), endFacing = scanFacing(1, 0);
    let heading = 0, facing = startFacing, flipS = startFacing;
    const norm = a => ((a + 540) % 360) - 180;
    const at = (p, dt) => {
      const d = L * p, pt = road.getPointAtLength(d), r = dirAt(d);
      if (r) { facing = sideOf(r.cos, facing); heading = r.ang; }
      if (p >= 1) facing = endFacing;
      /* tilt relative to level, in the sprite's own (possibly mirrored) frame, clamped */
      let tilt = norm(facing < 0 ? heading - 180 : heading);
      tilt = Math.max(-TILT, Math.min(TILT, tilt));
      if (p > .9) tilt *= 1 - Math.min(1, (p - .9) / .1); /* level out on the driveway */
      if (p < .1) tilt *= Math.max(0, p / .1); /* sit level at the base before it pulls away */
      if (p >= 1 || p <= 0) tilt = 0;
      /* ease the mirror instead of popping; dt === Infinity snaps (first frame, reduced motion) */
      const step = dt === Infinity ? 2 : 2 * (dt || 0) / FLIP_MS;
      flipS = flipS < facing ? Math.min(facing, flipS + step) : Math.max(facing, flipS - step);
      van.setAttribute("transform", `translate(${pt.x.toFixed(1)} ${pt.y.toFixed(1)}) rotate(${tilt.toFixed(1)}) scale(${flipS.toFixed(3)} 1)`);
      done.style.strokeDashoffset = (L * (1 - p)).toFixed(1);
      stops.forEach(li => li.classList.toggle("hit", p >= +li.dataset.at - 0.001));
    };
    const reset = () => { facing = startFacing; flipS = startFacing; heading = 0; };
    /* An animation, not tied to scrolling: drive, hold at the driveway, fade out, reset, fade in at the base.
       It only runs while the map is on screen, to save battery. */
    const DRIVE = 2600, HOLD = 1800, FADE = 400, LOOP = DRIVE + HOLD + FADE + FADE;
    const ease = t => t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
    let on = false, start = 0, last = 0, raf = 0;
    const tick = now => {
      const t = now - start, c = Math.floor(t / LOOP), k = t % LOOP, dt = now - last; last = now;
      /* after two runs the van parks level on the driveway and stays there until the map scrolls back into view */
      if (t >= LOOP + DRIVE) { van.style.opacity = "1"; at(1, dt); if (flipS !== facing) raf = requestAnimationFrame(tick); return; }
      if (k < DRIVE + HOLD) { van.style.opacity = "1"; at(k >= DRIVE ? 1 : ease(k / DRIVE), dt); }
      else if (k < DRIVE + HOLD + FADE) { van.style.opacity = String(1 - (k - DRIVE - HOLD) / FADE); at(1, dt); }
      else { if (van.dataset.reset !== String(c)) { van.dataset.reset = String(c); reset(); at(0, Infinity); }
        van.style.opacity = String((k - DRIVE - HOLD - FADE) / FADE); }
      if (on) raf = requestAnimationFrame(tick);
    };
    if (reduce || !("IntersectionObserver" in window)) { facing = endFacing; flipS = endFacing; at(1, Infinity); }
    else { at(0, Infinity); new IntersectionObserver(([e]) => {
      if (e.isIntersecting && !on) { on = true; reset(); at(0, Infinity); van.style.opacity = "1"; start = last = performance.now(); raf = requestAnimationFrame(tick); }
      else if (!e.isIntersecting) { on = false; cancelAnimationFrame(raf); }
    }).observe(route); }
  }

  /* booking form: validated in the page; the demo never sends anything */
  const form = document.getElementById("bookform");
  if (form) form.addEventListener("submit", e => {
    e.preventDefault();
    const f = new FormData(form), err = form.querySelector(".err");
    const check = () => { const f = new FormData(form), bad = {};
        [["name", "your name"], ["phone", "a phone number"], ["where", "where the car is parked"]].forEach(([k, v]) => { if (!String(f.get(k) || "").trim()) bad[k] = "Please add " + v + " so the tech can reach you."; });
        if (!bad.phone && String(f.get("phone")).replace(/\D/g, "").length < 10) bad.phone = "That phone number looks short. Use 10 digits, area code first.";
        return bad; };
      err.textContent = "";
      if (showFieldErrs(form, check)) return;
    const ok = document.querySelector(".order-ok");
    ok.querySelector("[data-o=name]").textContent = String(f.get("name")).trim().split(" ")[0];
    ok.querySelector("[data-o=when]").textContent = String(f.get("when")).toLowerCase();
    ok.querySelector("[data-o=what]").textContent = String(f.get("issue")).toLowerCase();
    ok.hidden = false; form.hidden = true; ok.scrollIntoView({ block: "center" });
  });
})();
