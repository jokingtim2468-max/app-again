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
/* ===== Per-client config: the only block the builder edits ===== */
const BIZ = {
  name: "Sandollar Turnover Co.",
  city: "Destin",
  area: "Destin, Miramar Beach, Santa Rosa Beach and Sandestin",
  phone: "(555) 555-0125",
  hours: "Turnovers booked by text or phone.",
  demoNote: "Example site for a fictional business. Photos: Unsplash and Pexels, credited in ../../shared/CREDITS.md. Sample reports and times are illustrative."
};

/* Shared behaviour for every page: fills BIZ fields, reveals blocks on scroll, runs Lenis with GSAP, and checks the booking form. */
(() => {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const tel = "+1" + BIZ.phone.replace(/\D/g, "");

  document.querySelectorAll("[data-biz]").forEach(e => { e.textContent = BIZ[e.dataset.biz]; });
  document.querySelectorAll("[data-tel]").forEach(e => { e.href = "tel:" + tel; });
  document.querySelectorAll("[data-call]").forEach(e => { e.textContent = "Call " + BIZ.phone; });

  /* blocks fade up once they are on screen; with reduced motion or no JS they just show */
  const io = new IntersectionObserver(entries => entries.forEach(en => {
    if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); }
  }), { rootMargin: "0px 0px -8% 0px" });
  if (reduce) document.querySelectorAll(".rv").forEach(el => el.classList.add("in"));
  else document.querySelectorAll(".rv").forEach(el => io.observe(el));

  /* smooth scroll: Lenis driven by the GSAP ticker; off for reduced motion */
  if (window.gsap && window.ScrollTrigger) gsap.registerPlugin(ScrollTrigger);
  if (!reduce && window.Lenis && window.gsap) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000));
    gsap.ticker.lagSmoothing(0);
  }
  addEventListener("load", () => { if (window.ScrollTrigger) ScrollTrigger.refresh(); });

  /* booking form: validated in the page; the demo never sends anything */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const check = () => { const f = new FormData(form), bad = {};
        [["name", "your name"], ["phone", "a phone number"], ["address", "the unit address"], ["checkout", "the checkout date"]].forEach(([k, v]) => { if (!String(f.get(k) || "").trim()) bad[k] = "Please add " + v + " so the scheduler can reach you."; });
        if (!bad.phone && String(f.get("phone")).replace(/\D/g, "").length < 10) bad.phone = "That phone number looks short. Use 10 digits, area code first.";
        return bad; };
      err.textContent = "";
      if (showFieldErrs(form, check)) return;
      const ok = document.querySelector(".confirm");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=when]").textContent = f.get("checkout");
      ok.querySelector("[data-o=checkin]").textContent = f.get("checkin") || "the next check-in";
      ok.hidden = false;
      form.hidden = true;
      ok.scrollIntoView({ block: "center", behavior: reduce ? "auto" : "smooth" });
    });
  }
})();
