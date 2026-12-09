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
/* Shared page code: business details, the solid top bar, reveal on scroll, the booking form.
   Edit only the BIZ block for a real client. */
const BIZ = {
  name: "Back Bay Outboard Service",
  city: "Key Largo",
  area: "Key Largo, Tavernier, Islamorada and Plantation Key",
  phone: "(555) 555-0137",
  hours: "Mon to Sat, 8 am to 5 pm. Pickup and delivery by arrangement.",
  demoNote: "Example site for a fictional business. Photos: Pexels (see ../../shared/CREDITS.md)."
};

(() => {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const tel = BIZ.phone.replace(/\D/g, "");

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:+" + tel);
  document.querySelectorAll("[data-call]").forEach(e => e.textContent = "Call " + BIZ.phone);
  document.title = document.title.replace("{biz}", BIZ.name);
  document.querySelectorAll("img").forEach(i => i.setAttribute("draggable", "false"));

  /* top bar: solid, the progress line along its bottom edge, the menu toggle */
  const top = document.querySelector(".top"), prog = top.querySelector(".prog"), menu = top.querySelector(".menu-btn");
  const onScroll = () => {
    const max = document.documentElement.scrollHeight - innerHeight;
    prog.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`;
  };
  addEventListener("scroll", onScroll, { passive: true }); onScroll();
  menu.addEventListener("click", () => {
    const open = top.classList.toggle("open");
    menu.setAttribute("aria-expanded", String(open));
    menu.textContent = open ? "Close" : "Menu";
  });

  /* reveal: content is visible without JS; with JS, blocks fade in as they reach the screen */
  const rv = [...document.querySelectorAll("[data-rv]")];
  if (reduce || !("IntersectionObserver" in window)) rv.forEach(el => el.classList.add("in"));
  else {
    rv.forEach(el => el.classList.add("rv"));
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
    rv.forEach(el => io.observe(el));
  }

  /* booking form: checked in the page; the demo never sends anything */
  const form = document.getElementById("bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const check = () => { const f = new FormData(form), bad = {};
        [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]].forEach(([k, v]) => { if (!String(f.get(k) || "").trim()) bad[k] = "Please add " + v + " so the shop can reach you."; });
        if (!bad.phone && String(f.get("phone")).replace(/\D/g, "").length < 10) bad.phone = "That phone number looks short. Use 10 digits, area code first.";
        return bad; };
      err.textContent = "";
      if (showFieldErrs(form, check)) return;
      const ok = document.querySelector(".booked");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=when]").textContent = f.get("when").replace(/^./, c => c.toLowerCase());
      ok.querySelector("[data-o=what]").textContent = f.get("issue").toLowerCase();
      ok.classList.add("on"); form.hidden = true; ok.scrollIntoView({ block: "center", behavior: reduce ? "auto" : "smooth" });
    });
  }
})();
