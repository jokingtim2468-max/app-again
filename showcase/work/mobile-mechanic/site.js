/* Roadside Palm Mobile Repair: shared page code. The business details live in BIZ. */
const BIZ = {
  name: "Roadside Palm Mobile Repair",
  short: "Roadside Palm",
  city: "Gainesville",
  area: "Gainesville, Alachua County and Ocala",
  phone: "(555) 555-0135",
  hours: "Call for today's hours.",
  demoNote: "Example site for a fictional business. Photos: Pexels (see ../../shared/CREDITS.md). The route map is an illustration, not a live location."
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
    let heading = -90, facing = 1;
    const at = p => {
      const d = L * p, pt = road.getPointAtLength(d);
      /* Point the van along the road: read the road's direction just around this spot. */
      const a = road.getPointAtLength(Math.max(0, d - 3)), b = road.getPointAtLength(Math.min(L, d + 3));
      const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy);
      if (len > .01) {
        const cos = dx / len;
        if (cos < -.2) facing = -1; else if (cos > .2) facing = 1; /* hysteresis: no flip-flop on straight-up roads */
        heading = Math.atan2(dy, dx) * 180 / Math.PI;
      }
      /* Facing left: mirror the van instead of turning it upside down. */
      let h = heading;
  if (p > .9) { const t = (p - .9) / .1, target = facing < 0 ? 180 : 0;
    let diff = ((target - h + 540) % 360) - 180; h += diff * t; }
  const turn = facing < 0 ? `rotate(${(h + 180).toFixed(1)}) scale(-1 1)` : `rotate(${h.toFixed(1)})`;
      van.setAttribute("transform", `translate(${pt.x.toFixed(1)} ${pt.y.toFixed(1)}) ${turn}`);
      done.style.strokeDashoffset = (L * (1 - p)).toFixed(1);
      stops.forEach(li => li.classList.toggle("hit", p >= +li.dataset.at - 0.001));
    };
    /* An animation, not tied to scrolling: the van drives to the driveway, waits, and starts again.
       It only runs while the map is on screen, to save battery. */
    const DRIVE = 2600, HOLD = 1800, LOOP = DRIVE + HOLD;
    const ease = t => t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
    let on = false, start = 0, raf = 0;
    const tick = now => {
      const k = ((now - start) % LOOP) / DRIVE;
      at(k >= 1 ? 1 : ease(k));
      if (on) raf = requestAnimationFrame(tick);
    };
    if (reduce || !("IntersectionObserver" in window)) at(1);
    else { at(0); new IntersectionObserver(([e]) => {
      if (e.isIntersecting && !on) { on = true; start = performance.now(); raf = requestAnimationFrame(tick); }
      else if (!e.isIntersecting) { on = false; cancelAnimationFrame(raf); }
    }).observe(route); }
  }

  /* booking form: validated in the page; the demo never sends anything */
  const form = document.getElementById("bookform");
  if (form) form.addEventListener("submit", e => {
    e.preventDefault();
    const f = new FormData(form), err = form.querySelector(".err");
    const miss = [["name", "your name"], ["phone", "a phone number"], ["where", "where the car is parked"]].filter(([k]) => !String(f.get(k) || "").trim()).map(([, v]) => v);
    if (miss.length) { err.textContent = "Please add " + (miss.length > 1 ? miss.slice(0, -1).join(", ") + " and " + miss.at(-1) : miss[0]) + " so the tech can reach you."; return; }
    if (String(f.get("phone")).replace(/\D/g, "").length < 10) { err.textContent = "That phone number looks short. Use 10 digits, area code first."; return; }
    err.textContent = "";
    const ok = document.querySelector(".order-ok");
    ok.querySelector("[data-o=name]").textContent = String(f.get("name")).trim().split(" ")[0];
    ok.querySelector("[data-o=when]").textContent = String(f.get("when")).toLowerCase();
    ok.querySelector("[data-o=what]").textContent = String(f.get("issue")).toLowerCase();
    ok.hidden = false; form.hidden = true; ok.scrollIntoView({ block: "center" });
  });
})();
