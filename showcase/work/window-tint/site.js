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
/* Per-client config: the only block to edit for a new business */
const BIZ = {
  name: "Sunshield Coast Tint",
  city: "West Palm Beach",
  area: "West Palm Beach, Lake Worth and Palm Beach Gardens",
  phone: "(555) 555-0133",
  hours: "Call to book a time.",
  demoNote: "Example site for a fictional business. Photos: Unsplash, credited in ../../shared/CREDITS.md."
};

{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const links = [["services.html", "Films and shades", "services"], ["work.html", "How we install", "work"], ["golive.html", "Make it live", "golive"]];

  /* top bar and footer are shared so every page stays in sync; there is no bottom bar on the phone */
  document.body.insertAdjacentHTML("afterbegin", `
  <nav class="top" aria-label="Main">
    <div class="top-in">
      <a class="mark" href="index.html" aria-label="${BIZ.name}, home">SC</a>
      <a class="word" href="index.html" data-biz="name"></a>
      <div class="top-links">${links.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</div>
      <a class="top-tel" data-tel></a>
      <a class="top-book" href="book.html">Book<span>&nbsp;a tint</span></a>
      <button class="menu-btn" type="button" aria-expanded="false" aria-controls="drawer">Menu</button>
      <div class="drawer" id="drawer">${links.map(([h, t]) => `<a href="${h}">${t}</a>`).join("")}<a class="drawer-tel" data-tel></a></div>
      <i class="top-prog" aria-hidden="true"></i>
    </div>
  </nav>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer class="foot"><div class="wrap foot-in">
    <div><b data-biz="name"></b><p class="fine">Window film for cars, homes and offices in <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <a data-tel></a></p><p class="fine" data-biz="hours"></p></div>
    <div><p><a href="book.html">Book a tint</a></p><p><a href="services.html">Florida light limits</a></p></div>
  </div></footer>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => { e.href = "tel:" + tel; e.textContent = BIZ.phone; });
  document.title = document.title.replace("{biz}", BIZ.name);

  const nav = document.querySelector(".top"), menu = nav.querySelector(".menu-btn"), prog = nav.querySelector(".top-prog");
  /* reading progress on the bar's bottom edge */
  let tick = false;
  const onScroll = () => { tick = false; const max = document.documentElement.scrollHeight - innerHeight;
    prog.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
  addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();
  menu.addEventListener("click", () => { const o = nav.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });

  /* booking form: validated in the page; the demo never sends anything */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const check = () => { const f = new FormData(form), bad = {};
        [["name", "your name"], ["phone", "a phone number"], ["car", "the car or window"]].forEach(([k, v]) => { if (!String(f.get(k) || "").trim()) bad[k] = "Please add " + v + "."; });
        if (!bad.phone && String(f.get("phone")).replace(/\D/g, "").length < 10) bad.phone = "That phone number looks short. Use 10 digits, area code first.";
        return bad; };
      err.textContent = "";
      if (showFieldErrs(form, check)) return;
      const ok = document.querySelector(".ok-box");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.classList.add("on"); form.hidden = true; ok.scrollIntoView({ block: "center" });
    });
  }
}
