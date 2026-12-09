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
/* ===== Per-client config: the only block the builder agent edits ===== */
const BIZ = {
  name: "Heronwood Screen & Cage Co.",
  city: "Tampa",
  area: "Tampa, Brandon, Riverview, Wesley Chapel and Lutz",
  phone: "(555) 555-0143",
  hours: "Call for today's hours. Storm-damage line: call the main number.",
  demoNote: "Example site for a fictional business. Photos: Unsplash (see ../../shared/CREDITS.md)."
};

/* ----- shared behaviour: business details, top bar menu, drawing and reveal ----- */
(() => {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const tel = BIZ.phone.replace(/\D/g, "");

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:" + tel);
  document.title = document.title.replace("{biz}", BIZ.name);

  /* phone: solid top bar with a menu sheet; closes on Escape or on a link */
  const bar = document.querySelector(".bar");
  const menu = bar && bar.querySelector(".menu-btn");
  if (menu) {
    const set = o => { bar.classList.toggle("open", o); menu.setAttribute("aria-expanded", String(o)); };
    menu.addEventListener("click", () => set(!bar.classList.contains("open")));
    bar.querySelectorAll(".sheet a").forEach(a => a.addEventListener("click", () => set(false)));
    addEventListener("keydown", e => { if (e.key === "Escape" && bar.classList.contains("open")) { set(false); menu.focus(); } });
  }

  /* the cage drawing: lines draw themselves when they reach the reader. CSS shows them fully drawn without JS or with reduced motion. */
  const drawn = document.querySelectorAll(".draw");
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("on"); io.unobserve(e.target); } }), { threshold: .25 });
    drawn.forEach(d => io.observe(d));
  } else drawn.forEach(d => d.classList.add("on"));
  requestAnimationFrame(() => document.querySelectorAll(".cover .draw").forEach(d => d.classList.add("on")));

  /* gentle reveal for blocks below the fold */
  const rv = document.querySelectorAll(".rv");
  if (!reduce && "IntersectionObserver" in window) {
    const ioR = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); ioR.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
    rv.forEach(el => ioR.observe(el));
  } else rv.forEach(el => el.classList.add("in"));

  /* smooth scroll (Lenis on the GSAP ticker) only when motion is allowed */
  if (!reduce && window.Lenis && window.gsap) {
    const lenis = new Lenis({ lerp: .1 });
    if (window.ScrollTrigger) lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* booking form: validated in the page; the demo never sends */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const check = () => { const f = new FormData(form), bad = {};
        [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]].forEach(([k, v]) => { if (!String(f.get(k) || "").trim()) bad[k] = "Please add " + v + " so the office can reach you."; });
        if (!bad.phone && String(f.get("phone")).replace(/\D/g, "").length < 10) bad.phone = "That phone number looks short. Use 10 digits, area code first.";
        return bad; };
      err.textContent = "";
      if (showFieldErrs(form, check)) return;
      const ok = document.querySelector(".ticket-ok");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=when]").textContent = f.get("when").replace(/^./, c => c.toLowerCase());
      ok.querySelector("[data-o=what]").textContent = f.get("issue").toLowerCase();
      ok.hidden = false; form.hidden = true; ok.scrollIntoView({ block: "center" });
    });
  }
})();
