/* ===== Per-client config: the only block the builder edits ===== */
const BIZ = {
  name: "Keelhaul Light Charters",
  city: "Punta Gorda",
  area: "Charlotte Harbor, Pine Island Sound and the Gulf",
  phone: "(239) 555-0163",
  hours: "Call for today's hours.",
  demoNote: "Sample site made by Gulfside Studio."
};

(() => {
  const page = document.body.dataset.page;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const tel = BIZ.phone.replace(/\D/g, "");
  const links = [["index.html", "Home", "home"], ["work.html", "The trip", "work"], ["services.html", "Rates", "services"]];

  /* the top bar and footer are shared, so every page stays in sync */
  document.body.insertAdjacentHTML("afterbegin", `
  <nav class="tab" aria-label="Main"><div class="tab-in">
    <a class="tab-logo" href="index.html">${BIZ.name}</a>
    <div class="tab-links" id="tab-links">${links.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</div>
    <a class="tab-tel" data-tel href="#" data-biz="phone"></a>
    <a class="call-m" data-tel href="#">Call</a>
    <a class="btn coral tab-book" href="book.html">Book a date</a>
    <button class="tab-menu" type="button" aria-expanded="false" aria-controls="tab-links">Menu</button>
  </div><i class="tab-progress" aria-hidden="true"></i></nav>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer class="foot"><div class="foot-in">
    <div><b data-biz="name"></b><p>Half-day, full-day and Keys trips from <span data-biz="city"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <a class="tel" data-tel href="#" data-biz="phone"></a></p><p data-biz="hours"></p><p><a href="golive.html">Owner: make it live</a></p></div>
  </div></footer>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:+1" + tel);
  document.querySelectorAll("[data-call]").forEach(e => e.textContent = "Call " + BIZ.phone);
  document.title = document.title.replace("{biz}", BIZ.name);

  /* top bar: solid paper tab. Its bottom rule fills with reading progress */
  const nav = document.querySelector(".tab"), menu = nav.querySelector(".tab-menu"), prog = nav.querySelector(".tab-progress");
  const onScroll = () => { const y = scrollY, max = document.documentElement.scrollHeight - innerHeight;
    prog.style.transform = `scaleX(${max > 0 ? Math.min(1, y / max) : 0})`; };
  addEventListener("scroll", onScroll, { passive: true }); onScroll();
  menu.addEventListener("click", () => { const o = nav.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });

  /* ===== booking form: validated in the page; the demo never sends ===== */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const miss = [["name", "your name"], ["phone", "a phone number"], ["date", "a date"]].filter(([k]) => !String(f.get(k) || "").trim()).map(([, v]) => v);
      if (miss.length) { err.textContent = "Please add " + (miss.length > 1 ? miss.slice(0, -1).join(", ") + " and " + miss.at(-1) : miss[0]) + " so the booking desk can reach you."; return; }
      if (String(f.get("phone")).replace(/\D/g, "").length < 10) { err.textContent = "That phone number looks short. Use 10 digits, area code first."; return; }
      err.textContent = "";
      const ok = form.querySelector(".ok");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=trip]").textContent = form.querySelector("input[name=trip]:checked").nextElementSibling.textContent;
      ok.querySelector("[data-o=date]").textContent = f.get("date");
      ok.classList.add("on"); form.querySelectorAll("label, fieldset, button").forEach(el => el.hidden = true); ok.scrollIntoView({ block: "center" });
    });
  }

  /* ===== calendar: mark the current month ===== */
  const m = new Date().getMonth() + 1;
  document.querySelectorAll(".cal tr").forEach(tr => { const c = tr.children[m]; if (c) c.classList.add("now"); });

  if (page !== "home") return;

  /* ===== home page: the dated log, the sun, and the reveal ===== */
  const today = document.querySelector("[data-today]");
  today.textContent = new Date().toLocaleDateString("en-US", { weekday: "long", day: "numeric", month: "long" });

  const hasGsap = typeof gsap !== "undefined" && typeof ScrollTrigger !== "undefined";
  if (hasGsap) gsap.registerPlugin(ScrollTrigger);
  if (!reduce && typeof Lenis !== "undefined" && hasGsap) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* headline words rise in */
  document.querySelectorAll("[data-split]").forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute("aria-label", txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(" ");
    if (hasGsap && !reduce) gsap.from(el.querySelectorAll(".w>span"), { yPercent: 110, duration: 1, ease: "expo.out", stagger: .06, delay: .15 });
  });
  if (hasGsap && !reduce) gsap.to(".dawn-photo", { yPercent: 10, ease: "none", scrollTrigger: { trigger: ".dawn", start: "top top", end: "bottom top", scrub: true } });

  /* the sun: a quadratic arc from sunrise to sunset. Hour entries fill in as the sun moves */
  const sec = document.querySelector(".sunlog"), hours = [...document.querySelectorAll(".hours li")];
  const sun = document.querySelector(".arc-sun"), clock = document.querySelector("[data-clock]");
  const P0 = [14, 150], P1 = [150, -90], P2 = [286, 150], first = 340, last = 990;   /* 05:40 to 16:30, in minutes */
  function setSun(p) {
    p = Math.min(1, Math.max(0, p)); const u = 1 - p;
    sun.setAttribute("cx", (u * u * P0[0] + 2 * u * p * P1[0] + p * p * P2[0]).toFixed(1));
    sun.setAttribute("cy", (u * u * P0[1] + 2 * u * p * P1[1] + p * p * P2[1]).toFixed(1));
    const mins = Math.round(first + p * (last - first)), hh = String(Math.floor(mins / 60)).padStart(2, "0"), mm = String(mins % 60).padStart(2, "0");
    clock.textContent = hh + ":" + mm;
    const idx = Math.min(hours.length - 1, Math.floor(p * hours.length));
    hours.forEach((li, k) => { li.classList.toggle("on", k <= idx); li.classList.toggle("now", k === idx); });
  }
  setSun(0);

  /* desktop with motion: the stick is pinned and the sun follows the scroll */
  if (hasGsap && !reduce && matchMedia("(min-width: 861px)").matches) {
    document.documentElement.classList.add("motion");
    ScrollTrigger.create({ trigger: sec, start: "top top", end: "bottom bottom", onUpdate: s => setSun(s.progress) });
  } else {
    /* phone, tablet and reduced motion: the entry in the middle of the screen sets the sun */
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) setSun(+e.target.dataset.i / (hours.length - 1)); }),
      { rootMargin: "-45% 0px -45% 0px" });
    hours.forEach(li => io.observe(li));
  }

  /* reveal for the blocks below the fold */
  if (hasGsap && !reduce) {
    ScrollTrigger.batch(".crew-text > *, .season-head, .ticket", { start: "top 90%", once: true,
      onEnter: els => gsap.fromTo(els, { opacity: 0, y: 22 }, { opacity: 1, y: 0, duration: .9, ease: "power3.out", stagger: .08 }) });
  }
  addEventListener("load", () => hasGsap && ScrollTrigger.refresh());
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
