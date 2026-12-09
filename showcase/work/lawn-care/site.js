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
  name: "Palmetto Ridge Lawn Co.",
  city: "Lakeland",
  area: "Lakeland, Winter Haven and Plant City",
  phone: "(555) 555-0148",
  hours: "Mon to Sat, 7 am to 6 pm.",
  demoNote: "Example site for a fictional business. Photos: Unsplash and Pexels, credited in ../../shared/CREDITS.md."
};

{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const pages = [["index.html", "Home", "home"], ["services.html", "Plans", "services"], ["work.html", "How a visit goes", "work"], ["book.html", "Book", "book"]];
  const linkHtml = pages.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("");

  /* one solid top bar on every page (never see-through); phone gets a menu sheet and a bottom bar */
  document.body.insertAdjacentHTML("afterbegin", `
  <header class="topbar" id="top"><div class="wrap">
    <a class="brand" href="index.html"><i class="brand-mark" aria-hidden="true"></i><span data-biz="name"></span></a>
    <nav class="links" aria-label="Main">${linkHtml}</nav>
    <a class="tel" data-tel data-call></a>
    <a class="btn top-book" href="book.html">Book a visit</a>
    <button class="menu-btn" type="button" aria-expanded="false" aria-controls="sheet">Menu</button>
    <div class="sheet" id="sheet">${linkHtml}<a href="tel:${tel}">Call ${BIZ.phone}</a></div>
    <i class="meter" aria-hidden="true"></i>
  </div></header>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer><div class="wrap">
    <div><b data-biz="name"></b><p>Lawn care for <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <a data-tel data-call></a></p><p data-biz="hours"></p></div>
    <div><p><a href="services.html">Plans and add-ons</a></p><p><a href="work.html">How a visit goes</a></p><p><a href="golive.html">Owner checklist before going live</a></p></div>
  </div></footer>
  <nav class="bottombar" aria-label="Quick actions">
    <a href="tel:${tel}">Call</a><a href="services.html">Plans</a><a class="hot" href="book.html">Book</a>
  </nav>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:" + tel);
  document.querySelectorAll("[data-call]").forEach(e => e.textContent = BIZ.phone);
  document.title = document.title.replace("{biz}", BIZ.name);

  /* photos are never dragged */
  document.querySelectorAll("img").forEach(i => i.setAttribute("draggable", "false"));
  addEventListener("dragstart", e => { if (e.target.tagName === "IMG") e.preventDefault(); });

  /* top bar: reading progress along its bottom edge, menu sheet on phone */
  const top = document.getElementById("top"), menu = top.querySelector(".menu-btn"), meter = top.querySelector(".meter");
  let tick = false;
  const onScroll = () => { tick = false; const max = document.documentElement.scrollHeight - innerHeight;
    meter.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
  addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();
  menu.addEventListener("click", () => { const o = top.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });
  top.querySelectorAll(".sheet a").forEach(a => a.addEventListener("click", () => { top.classList.remove("open"); menu.setAttribute("aria-expanded", false); }));

  /* gentle reveal for blocks below the fold (CSS hides .rise only when JS runs) */
  if (!("IntersectionObserver" in window)) document.querySelectorAll(".rise").forEach(el => el.classList.add("in"));
  else { const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
    document.querySelectorAll(".rise").forEach(el => io.observe(el)); }

  /* visit note: each line ticks as the visit reaches it (demo, nothing is saved) */
  const note = document.querySelector(".note");
  if (note && "IntersectionObserver" in window) {
    const lis = [...note.querySelectorAll("li")];
    const ioN = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { const k = +e.target.dataset.at; lis.forEach((li, j) => li.classList.toggle("tick", j <= k)); } }), { rootMargin: "-40% 0px -40% 0px" });
    document.querySelectorAll(".visit li[data-at]").forEach(s => ioN.observe(s));
  }

  /* booking form: demo only, nothing is sent */
  const form = document.getElementById("bookform");
  if (form) {
    const ok = document.querySelector(".ok"), err = form.querySelector(".err");
    form.addEventListener("submit", e => {
      e.preventDefault(); const f = new FormData(form), name = (f.get("name") || "").trim();
      const check = () => { const g = new FormData(form), bad = {};
        if (!String(g.get("name") || "").trim()) bad.name = "Add your name so we can call you back.";
        if (String(g.get("phone") || "").replace(/\D/g, "").length < 10) bad.phone = "Add a 10-digit phone number so we can call you back.";
        return bad; };
      err.textContent = "";
      if (showFieldErrs(form, check)) return; ok.querySelector('[data-o="name"]').textContent = name.split(" ")[0];
      ok.querySelector('[data-o="when"]').textContent = f.get("when");
      ok.querySelector('[data-o="what"]').textContent = (f.get("issue") || "a visit").toLowerCase();
      ok.querySelector('[data-o="grass"]').textContent = f.get("grass") === "Not sure" ? "we will check at the walk-around" : f.get("grass");
      ok.classList.add("on"); form.hidden = true; });
  }
}
