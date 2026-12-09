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
/* Per-client config and the shared page code: top bar, footer, call bar, reveals, before and after slider, booking form. */

/* ===== Per-client config: the only block the builder agent edits ===== */
const BIZ = {
  name: "Tidewater Roof Wash Co.",
  city: "Sarasota",
  area: "Sarasota, Siesta Key, Lakewood Ranch and Venice",
  phone: "(555) 555-0109",
  hours: "Call for today's hours.",
  demoNote: "Example site for a fictional business. Photos: Pexels and Unsplash (see ../../shared/CREDITS.md)."
};

{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const pages = [["index.html", "Home", "home"], ["services.html", "Services", "services"], ["work.html", "The wash", "work"], ["book.html", "Estimate", "book"], ["golive.html", "Go live", "golive"]];

  /* top bar and footer are shared, so every page stays in sync */
  document.body.insertAdjacentHTML("afterbegin", `
  <nav class="topbar" aria-label="Main"><div class="wrap">
    <a class="logo" href="index.html"><i aria-hidden="true"></i><span data-biz="name"></span></a>
    <div class="links">${pages.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</div>
    <span class="tel" data-biz="phone"></span>
    <a class="btn" href="book.html">Free estimate</a>
    <button class="menu" type="button" aria-expanded="false" aria-label="Open the menu">Menu</button>
    <i class="bar" aria-hidden="true"></i>
  </div></nav>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer class="foot"><div class="wrap">
    <div><b data-biz="name"></b><p>Soft-wash roof cleaning for <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <a href="tel:${tel}" data-biz="phone"></a></p><p data-biz="hours"></p></div>
  </div></footer>
  <div class="callbar"><a class="btn" data-tel data-call></a></div>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:" + tel);
  document.querySelectorAll("[data-call]").forEach(e => e.textContent = "Call " + BIZ.phone);
  document.title = document.title.replace("{biz}", BIZ.name);

  /* photos used by drags are not draggable */
  document.querySelectorAll("img").forEach(i => i.draggable = false);
  document.addEventListener("dragstart", e => { if (e.target.tagName === "IMG") e.preventDefault(); });

  /* reading progress along the bottom edge of the top bar */
  const nav = document.querySelector(".topbar"), menu = nav.querySelector(".menu"), bar = nav.querySelector(".bar");
  let tick = false;
  const onScroll = () => { tick = false; const max = document.documentElement.scrollHeight - innerHeight;
    bar.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
  addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();
  menu.addEventListener("click", () => { const o = nav.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });

  /* gentle reveal for blocks below the fold (only runs with JavaScript on) */
  const ioR = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); ioR.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
  document.querySelectorAll(".rv").forEach(el => ioR.observe(el));

  /* before and after: a native range input drives the wipe, so keyboard and touch both work */
  document.querySelectorAll("[data-compare]").forEach(box => {
    const range = box.querySelector("input[type=range]");
    const set = () => box.style.setProperty("--pos", range.value + "%");
    range.addEventListener("input", set); set();
  });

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
      const ok = document.querySelector(".sent");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=when]").textContent = f.get("when").replace(/^./, c => c.toLowerCase());
      ok.querySelector("[data-o=what]").textContent = String(f.get("issue")).toLowerCase();
      ok.classList.add("on"); form.hidden = true; ok.scrollIntoView({ block: "center" });
    });
  }
}
