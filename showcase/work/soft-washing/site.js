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
  name: "Mangrove Bay Soft Wash",
  city: "Fort Myers",
  area: "Fort Myers, Cape Coral, Estero and Bonita Springs",
  phone: "(555) 555-0111",
  hours: "Call to book a time.",
  demoNote: "Example site for a fictional business. Photos: Unsplash and Pexels."
};

/* Shared pieces: the top bar, the footer and the call bar. Every page gets the same ones. */
{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const links = [["index.html", "Home", "home"], ["services.html", "Surfaces", "services"], ["work.html", "Our visit", "work"], ["golive.html", "Make it live", "golive"]];

  document.body.insertAdjacentHTML("afterbegin", `
  <a class="skip" href="#main">Skip to the content</a>
  <header class="top" id="top">
    <div class="top-in">
      <a class="brand" href="index.html"><i class="brand-mark" aria-hidden="true"></i><span data-biz="name"></span></a>
      <nav class="top-links" aria-label="Main" id="top-links">${links.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</nav>
      <a class="top-tel" data-tel></a>
      <a class="pill top-cta" href="book.html">Book a visit</a>
      <button class="top-menu" type="button" aria-expanded="false" aria-controls="top-links">Menu</button>
    </div>
    <i class="bar" aria-hidden="true"></i>
  </header>`);

  document.body.insertAdjacentHTML("beforeend", `
  <footer><div class="frame">
    <div><b data-biz="name"></b><p>Soft washing for <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <a data-tel></a></p><p data-biz="hours"></p></div>
  </div></footer>
  <div class="callbar"><a class="pill" data-tel data-call></a></div>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => { e.href = "tel:+1" + tel; if (!e.textContent) e.textContent = BIZ.phone; });
  document.querySelectorAll("[data-call]").forEach(e => e.textContent = "Call " + BIZ.phone);
  document.title = document.title.replace("{biz}", BIZ.name);

  /* top bar: solid. It slides away on the way down and returns on the way up. Its bottom edge shows reading progress. */
  const top = document.getElementById("top"), menu = top.querySelector(".top-menu"), bar = top.querySelector(".bar");
  let lastY = scrollY, tick = false;
  const onScroll = () => {
    tick = false;
    const y = scrollY, max = document.documentElement.scrollHeight - innerHeight;
    bar.style.transform = `scaleX(${max > 0 ? Math.min(1, y / max) : 0})`;
    if (!top.classList.contains("open") && !top.contains(document.activeElement)) top.classList.toggle("away", y > lastY + 4 && y > 240);
    if (y < lastY - 4 || y < 240) top.classList.remove("away");
    lastY = y;
  };
  addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
  top.addEventListener("focusin", () => top.classList.remove("away"));
  menu.addEventListener("click", () => { const open = top.classList.toggle("open"); menu.setAttribute("aria-expanded", String(open)); top.classList.remove("away"); });
  top.querySelectorAll(".top-links a").forEach(a => a.addEventListener("click", () => { top.classList.remove("open"); menu.setAttribute("aria-expanded", "false"); }));
  onScroll();

  /* gentle reveal for blocks below the fold */
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
  document.querySelectorAll(".rv").forEach(el => io.observe(el));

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
      ok.querySelector("[data-o=what]").textContent = f.get("issue").toLowerCase();
      ok.classList.add("on"); form.hidden = true; ok.scrollIntoView({ block: "center" });
    });
  }
}
