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

  /* phone bottom dock slides away while the game is on screen, so it never covers the game or its result */
  const dock = document.querySelector(".dock"), play = document.getElementById("play");
  if (dock && play && "IntersectionObserver" in window)
    new IntersectionObserver(([e]) => dock.classList.toggle("away", e.isIntersecting), { threshold: 0.05 }).observe(play);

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
    const at = p => {
      const pt = road.getPointAtLength(L * p);
      van.setAttribute("transform", `translate(${pt.x.toFixed(1)} ${pt.y.toFixed(1)})`);
      done.style.strokeDashoffset = (L * (1 - p)).toFixed(1);
      stops.forEach(li => li.classList.toggle("hit", p >= +li.dataset.at - 0.001));
    };
    /* progress 0 when the route sits low on screen, 1 once it has scrolled past the top */
    const onRoute = () => { const r = route.getBoundingClientRect(), vh = innerHeight;
      at(Math.min(1, Math.max(0, (vh * .12 - r.top) / (r.height + vh * .04)))); };
    if (reduce) at(1);
    else { addEventListener("scroll", () => requestAnimationFrame(onRoute), { passive: true }); addEventListener("resize", onRoute); onRoute(); }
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
