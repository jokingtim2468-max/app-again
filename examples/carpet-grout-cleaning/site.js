/* ===== Per-client config: the only block the builder agent edits ===== */
const BIZ = {
  name: "Pelican Grove Floor Care",
  city: "Clearwater",
  area: "Clearwater, Largo, Dunedin and Safety Harbor",
  phone: "(555) 555-0127",
  hours: "Mon to Sat, 8 am to 6 pm. Text us any time.",
  demoNote: "Sample site made by Gulfside Studio."
};

(() => {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const page = document.body.dataset.page;
  const tel = "tel:" + BIZ.phone.replace(/\D/g, "");
  const links = [["services.html", "Services", "services"], ["work.html", "How we work", "work"]];

  /* top bar: solid, one slim row. Links show from 1000px, the phone and Book button from 700px, Call + Menu below that */
  document.body.insertAdjacentHTML("afterbegin", `
  <nav class="bar" aria-label="Main"><div class="bar-in">
    <a class="logo" href="index.html"><span>Pelican Grove</span><span class="kind">Floor Care</span></a>
    <div class="links">${links.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</div>
    <a class="phone" href="${tel}">${BIZ.phone}</a>
    <a class="book btn" href="book.html"${page === "book" ? ' aria-current="page"' : ""}>Book a visit</a>
    <a class="callm" href="${tel}">Call</a>
    <button class="menu" type="button" aria-expanded="false" aria-controls="menu-panel">Menu</button>
    <div class="panel" id="menu-panel">
      ${links.map(([h, t]) => `<a href="${h}">${t}</a>`).join("")}
      <a href="book.html">Book a visit</a>
      <a href="${tel}">Call ${BIZ.phone}</a>
    </div>
    <i class="prog" aria-hidden="true"></i>
  </div></nav>`);

  document.body.insertAdjacentHTML("beforeend", `
  <footer><div class="wrap">
    <div><b data-biz="name"></b><p>Carpet, tile and grout cleaning for <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
    <nav aria-label="Footer"><a href="services.html">Services</a><a href="work.html">How we work</a><a href="book.html">Book a visit</a><a href="golive.html">Make it live</a></nav>
    <div><a href="${tel}" data-biz-phone></a><p data-biz="hours"></p></div>
  </div></footer>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-biz-phone]").forEach(e => e.textContent = BIZ.phone);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = tel);
  document.querySelectorAll("[data-call]").forEach(e => e.textContent = "Call " + BIZ.phone);
  document.title = document.title.replace("{biz}", BIZ.name);

  /* menu panel for narrow screens */
  const bar = document.querySelector(".bar"), menu = bar.querySelector(".menu"), panel = bar.querySelector(".panel");
  const setMenu = open => { panel.classList.toggle("open", open); menu.setAttribute("aria-expanded", open); menu.textContent = open ? "Close" : "Menu"; };
  menu.addEventListener("click", () => setMenu(!panel.classList.contains("open")));
  addEventListener("keydown", e => { if (e.key === "Escape" && panel.classList.contains("open")) { setMenu(false); menu.focus(); } });

  /* reading progress along the bar's bottom edge */
  const prog = bar.querySelector(".prog");
  const onScroll = () => { const max = document.documentElement.scrollHeight - innerHeight; prog.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
  addEventListener("scroll", onScroll, { passive: true }); onScroll();

  /* reveal blocks as they come in; without JS they stay visible (see .js class in style.css) */
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
  document.querySelectorAll(".rv").forEach(el => io.observe(el));

  /* ===== smooth scroll (Lenis) and the macro zoom (GSAP ScrollTrigger), skipped for reduced motion ===== */
  const hasMotion = !reduce && window.gsap && window.ScrollTrigger && window.Lenis;
  if (hasMotion) {
    gsap.registerPlugin(ScrollTrigger);
    const lenis = new Lenis({ lerp: .1 });
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }
  const plate = document.querySelector(".plate"), cover = document.querySelector(".cover");
  if (plate && cover) {
    if (reduce) plate.style.transform = "scale(2.2)";                    // still a macro view, no motion
    else if (hasMotion) gsap.fromTo(plate, { scale: 1.35 }, { scale: 3.3, ease: "none",
      scrollTrigger: { trigger: cover, start: "top top", end: "bottom top", scrub: .6 } });
  }
  addEventListener("load", () => window.ScrollTrigger && ScrollTrigger.refresh());

  /* ===== dirty / clean seam: drag the photo, or use the slider (mouse, touch, keyboard) ===== */
  const fig = document.getElementById("macro"), range = document.getElementById("seam");
  if (fig && range) {
    const put = v => { fig.style.setProperty("--x", v + "%"); range.value = v; };
    range.addEventListener("input", () => put(range.value));
    let drag = false;
    const fromPointer = e => { const r = fig.getBoundingClientRect(); put(Math.round(Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * 100)); };
    fig.addEventListener("pointerdown", e => { if (e.target === range) return; drag = true; fig.setPointerCapture(e.pointerId); fromPointer(e); });
    fig.addEventListener("pointermove", e => { if (drag) fromPointer(e); });
    const stop = () => { drag = false; };
    fig.addEventListener("pointerup", stop); fig.addEventListener("pointercancel", stop);
  }

  /* ===== booking form: checked in the page; the demo never sends ===== */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err"), ok = document.querySelector(".ok");
      const miss = [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]].filter(([k]) => !String(f.get(k) || "").trim()).map(([, v]) => v);
      if (miss.length) { err.textContent = "Please add " + (miss.length > 1 ? miss.slice(0, -1).join(", ") + " and " + miss.at(-1) : miss[0]) + "."; return; }
      if (String(f.get("phone")).replace(/\D/g, "").length < 10) { err.textContent = "That phone number looks short. Use 10 digits, area code first."; return; }
      const floors = form.querySelectorAll('input[name="floor"]:checked');
      if (!floors.length) { err.textContent = "Pick at least one floor type so we bring the right method."; return; }
      err.textContent = "";
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=when]").textContent = f.get("when").toLowerCase();
      ok.querySelector("[data-o=what]").textContent = [...floors].map(c => c.value.toLowerCase()).join(", ");
      ok.classList.add("on"); form.hidden = true; ok.scrollIntoView({ block: "center" });
    });
  }
})();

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
