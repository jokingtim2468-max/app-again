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
  name: "Coquina Coast Paver Care",
  city: "Jacksonville",
  area: "Jacksonville and St. Johns County",
  phone: "(555) 555-0115",
  hours: "Mon to Sat, 7 am to 6 pm.",
  demoNote: "Example site for a fictional business. Photos: Pexels and Unsplash, credited in ../../shared/CREDITS.md. The sealed swatches are colour-graded copies of the same photos."
};

{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const pages = [["index.html", "Home", "home"], ["services.html", "Services", "services"], ["work.html", "How we work", "work"], ["book.html", "Book a visit", "book"], ["golive.html", "Make it live", "golive"]];

  /* the top bar and footer are shared, so every page stays in sync */
  document.body.insertAdjacentHTML("afterbegin", `
  <nav class="top" aria-label="Main"><div class="in">
    <a class="brand" href="index.html"><span class="chip" aria-hidden="true"></span><span data-biz="name"></span></a>
    <div class="tabs" id="tabs">${pages.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</div>
    <a class="tel" data-biz="phone" data-tel></a>
    <a class="quote" href="book.html">Get a quote</a>
    <button class="menu" type="button" aria-expanded="false" aria-controls="tabs">Menu</button>
    <i class="prog" aria-hidden="true"></i>
  </div></nav>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer class="foot"><div class="wrap foot-in">
    <div><p class="brand" style="font-size:1.25rem;color:var(--ink)"><span class="chip" aria-hidden="true"></span><span data-biz="name"></span></p>
      <p>Brick paver cleaning, joint sand and sealing for <span data-biz="area"></span>.</p>
      <p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <a class="tel" data-tel data-call></a></p><p data-biz="hours"></p><p><a href="golive.html">Make it live</a></p></div>
  </div></footer>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:" + tel);
  document.querySelectorAll("[data-call]").forEach(e => e.textContent = BIZ.phone);
  document.title = document.title.replace("{biz}", BIZ.name);

  const nav = document.querySelector(".top"), menu = nav.querySelector(".menu");
  /* reading progress along the bottom of the solid bar */
  { const prog = nav.querySelector(".prog");
    const onScroll = () => { const y = scrollY, max = document.documentElement.scrollHeight - innerHeight;
      prog.style.transform = `scaleX(${max > 0 ? Math.min(1, y / max) : 0})`; };
    addEventListener("scroll", onScroll, { passive: true }); onScroll(); }
  menu.addEventListener("click", () => { const o = nav.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });
  nav.querySelectorAll(".tabs a").forEach(a => a.addEventListener("click", () => { nav.classList.remove("open"); menu.setAttribute("aria-expanded", "false"); }));

  /* gentle reveal for blocks below the fold (CSS hides [data-reveal] only when JS runs) */
  const ioR = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); ioR.unobserve(e.target); } }), { rootMargin: "0px 0px -10% 0px" });
  document.querySelectorAll(".rv, [data-reveal]").forEach(el => ioR.observe(el));

  /* ===== booking form: validated in the page; the demo never sends ===== */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const check = () => { const f = new FormData(form), bad = {};
        [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]].forEach(([k, v]) => { if (!String(f.get(k) || "").trim()) bad[k] = "Please add " + v + " so we can reach you."; });
        if (!bad.phone && String(f.get("phone")).replace(/\D/g, "").length < 10) bad.phone = "That phone number looks short. Use 10 digits, area code first.";
        return bad; };
      err.textContent = "";
      if (showFieldErrs(form, check)) return;
      const ok = document.querySelector(".ok");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=when]").textContent = f.get("when").replace(/^./, c => c.toLowerCase());
      ok.querySelector("[data-o=what]").textContent = f.get("surface").toLowerCase();
      ok.classList.add("on"); form.hidden = true; ok.scrollIntoView({ block: "center" });
    });
  }
}
