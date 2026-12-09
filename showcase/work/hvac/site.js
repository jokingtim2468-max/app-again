/* ===== Per-client config: the only block the builder agent edits ===== */
const BIZ = {
  name: "Sawgrass Air & Heat",
  short: "Sawgrass",
  city: "Ocala, FL",
  area: "Ocala, Belleview, Dunnellon and Summerfield",
  phone: "(555) 555-0142",
  hours: "Mon to Sat, 7 am to 7 pm. Emergency line 24/7.",
  startTemp: 94,   // illustrative indoor reading before the visit, in °F
  setpoint: 72,    // default thermostat setpoint shown on the dial
  demoNote: "Sample site made by Gulfside Studio."
};

{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const pages = [["index.html", "Home", "home"], ["services.html", "Services", "services"], ["work.html", "How a visit goes", "work"], ["book.html", "Book", "book"], ["golive.html", "Make it live", "golive"]];

  /* one solid top bar and one footer, shared by every page */
  document.body.insertAdjacentHTML("afterbegin", `
  <header class="top" id="top"><div class="wrap">
    <a class="logo" href="index.html" aria-label="${BIZ.name}, home"><i aria-hidden="true"></i><span><span class="full" data-biz="name"></span><span class="short" data-biz="short"></span></span></a>
    <nav class="links" aria-label="Main">${pages.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</nav>
    <a class="tel" data-tel data-biz-tel>${BIZ.phone}</a>
    <a class="btn sm" href="book.html">Book a visit</a>
    <a class="call-m" data-tel>Call</a>
    <button class="menu" type="button" aria-expanded="false" aria-controls="top">Menu</button>
    <i class="prog" aria-hidden="true"></i>
  </div></header>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer><div class="wrap foot">
    <div><b data-biz="name"></b><p>Air conditioning and heating for <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <a data-tel data-biz-tel></a></p><p data-biz="hours"></p></div>
  </div></footer>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-biz-tel]").forEach(e => e.textContent = BIZ.phone);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:+1" + tel);
  document.title = document.title.replace("{biz}", BIZ.name);

  const top = document.getElementById("top"), menu = top.querySelector(".menu");
  menu.addEventListener("click", () => { const o = top.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });

  /* reading progress: the thin heat-coloured line on the bottom edge of the bar */
  const prog = top.querySelector(".prog"); let tick = false;
  const onScroll = () => { tick = false; const max = document.documentElement.scrollHeight - innerHeight;
    prog.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
  addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();

  /* gentle reveal for blocks below the fold (CSS only sets the hidden state when JS runs) */
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
  document.querySelectorAll(".rv").forEach(el => io.observe(el));

  /* work page: the photo on the left follows the step in view on the right */
  const visit = document.querySelector(".visit-steps");
  if (visit) {
    const steps = [...visit.querySelectorAll("li")], pic = document.getElementById("visit-pic"), cap = document.getElementById("visit-cap");
    const show = i => { steps.forEach((s, k) => s.classList.toggle("on", k === i)); const d = steps[i].dataset;
      if (pic.getAttribute("src") !== d.img) { pic.src = d.img; pic.alt = d.alt; } cap.textContent = d.cap; };
    const ioV = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) show(steps.indexOf(e.target)); }), { rootMargin: "-42% 0px -42% 0px" });
    steps.forEach(s => ioV.observe(s)); show(0);
  }

  /* book page: validated in the page; the demo never sends anything */
  const form = document.getElementById("bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const miss = [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]].filter(([k]) => !String(f.get(k) || "").trim()).map(([, v]) => v);
      if (miss.length) { err.textContent = "Please add " + (miss.length > 1 ? miss.slice(0, -1).join(", ") + " and " + miss.at(-1) : miss[0]) + " so we can call you back."; return; }
      if (String(f.get("phone")).replace(/\D/g, "").length < 10) { err.textContent = "That phone number looks short. Use 10 digits, area code first."; return; }
      if (!/^\d{5}$/.test(String(f.get("zip")).trim())) { err.textContent = "ZIP codes are five digits."; return; }
      err.textContent = "";
      const ok = document.getElementById("booked");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=when]").textContent = f.get("when");
      ok.querySelector("[data-o=what]").textContent = f.get("issue");
      form.hidden = true; ok.hidden = false; ok.scrollIntoView({ block: "center" });
    });
  }
}

/* ===== phone check: a short number gets a message right under the phone field ===== */
document.addEventListener("submit", e => {
  const tel = e.target.querySelector && e.target.querySelector('input[type="tel"]');
  if (!tel) return;
  const id = (tel.id || tel.name || "phone") + "-msg";
  let m = document.getElementById(id);
  if (!m) {
    m = document.createElement("p"); m.id = id; m.className = "field-msg"; m.setAttribute("aria-live", "polite");
    m.style.cssText = "margin:6px 0 0;font-size:16px;font-weight:600;grid-column:1/-1";
    const lab = tel.closest("label"); (lab || tel).insertAdjacentElement("afterend", m);
    tel.setAttribute("aria-describedby", ((tel.getAttribute("aria-describedby") || "") + " " + id).trim());
    tel.addEventListener("input", () => { if (tel.value.replace(/\D/g, "").length >= 10) { m.textContent = ""; tel.removeAttribute("aria-invalid"); } });
  }
  const n = tel.value.replace(/\D/g, "").length;
  if (n > 0 && n < 10) {
    e.preventDefault(); e.stopImmediatePropagation();
    m.textContent = "That phone number looks short. Use 10 digits, area code first.";
    tel.setAttribute("aria-invalid", "true"); tel.focus();
  } else { m.textContent = ""; tel.removeAttribute("aria-invalid"); }
}, true);
