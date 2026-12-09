/* Saltline Hull Co. shell and page motion. */

/* ===== Per-client config: the only block the builder agent edits ===== */
const BIZ = {
  name: "Saltline Hull Co.",
  city: "Fort Myers",
  area: "Fort Myers, Cape Coral, Sanibel and Naples",
  phone: "(239) 555-0163",
  hours: "Call for today's hours.",
  demoNote: "Sample site made by Gulfside Studio."
};

{
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  if (reduce) document.documentElement.classList.add("still");

  /* top bar: monogram in the middle, two links either side, a menu on phones */
  const L = ([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`;
  const ALL = [["index.html", "Home", "home"], ["work.html", "How a detail goes", "work"], ["services.html", "Packages and prices", "services"], ["book.html", "Book a detail", "book"], ["golive.html", "Go live", "golive"]];
  document.body.insertAdjacentHTML("afterbegin", `
  <nav class="top" aria-label="Main">
    <div class="top-in">
      <div class="links l">${L(ALL[1])}${L(ALL[2])}</div>
      <a class="mark" href="index.html" aria-label="${BIZ.name}, home"><svg viewBox="0 0 28 28" aria-hidden="true"><circle cx="14" cy="6" r="2.6"/><path d="M14 8.6V23M9 11.5h10M6.5 17.5c0 4.2 3.4 6.5 7.5 6.5s7.5-2.3 7.5-6.5M6.5 17.5l2.2-3.4M21.5 17.5l-2.2-3.4"/></svg><span data-biz="name"></span></a>
      <div class="links r">${L(ALL[4])}<a class="btn-s" href="book.html"${page === "book" ? ' aria-current="page"' : ""}>Book a detail</a></div>
      <a class="call-m" href="tel:+1${tel}">Call</a>
      <button class="menu" type="button" aria-expanded="false" aria-controls="drop">Menu</button>
    </div>
    <div class="drop" id="drop">${ALL.map(L).join("")}</div>
    <i class="bar" aria-hidden="true"></i>
  </nav>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer><div class="wrap foot">
    <div><b data-biz="name"></b><p>Hand detailing for boats in <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <a data-tel data-biz="phone"></a></p><p data-biz="hours"></p></div>
  </div></footer>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:+1" + tel);
  document.title = document.title.replace("{biz}", BIZ.name);

  const nav = document.querySelector(".top"), menu = nav.querySelector(".menu"), bar = nav.querySelector(".bar");
  menu.addEventListener("click", () => { const o = nav.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });
  /* the brass line along the bottom of the bar shows how far down the page you are */
  let tick = false;
  const onScroll = () => { tick = false; const max = document.documentElement.scrollHeight - innerHeight;
    bar.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
  addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();

  /* smooth scroll (Lenis, synced to GSAP) unless the visitor asked for less motion */
  if (window.gsap && window.ScrollTrigger) gsap.registerPlugin(ScrollTrigger);
  if (window.gsap && window.Lenis && !reduce) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  if (window.gsap) {
    /* headline: words rise into place */
    document.querySelectorAll("[data-split]").forEach(el => {
      const txt = el.textContent.trim(); el.setAttribute("aria-label", txt);
      el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(" ");
      if (!reduce) gsap.from(el.querySelectorAll(".w>span"), { yPercent: 110, duration: 1, ease: "expo.out", stagger: .06, delay: .1 });
    });

    /* brass rules draw across the page as they come into view */
    document.querySelectorAll("[data-brass]").forEach(el => {
      if (reduce) return;
      gsap.fromTo(el, { scaleX: 0 }, { scaleX: 1, duration: 1.6, ease: "expo.out", scrollTrigger: { trigger: el, start: "top 94%", once: true } });
    });

    /* blocks settle in as they arrive */
    ScrollTrigger.batch("[data-rv]", { start: "top 92%", once: true,
      onEnter: els => gsap.to(els, { opacity: 1, y: 0, duration: reduce ? 0 : .9, ease: "power3.out", stagger: reduce ? 0 : .08 }) });
    addEventListener("load", () => ScrollTrigger.refresh());
  } else {
    /* no GSAP loaded: show everything */
    document.documentElement.classList.add("still");
  }

  /* booking form: validated in the page; the demo never sends anything */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const miss = [["name", "your name"], ["phone", "a phone number"], ["zip", "the marina ZIP code"]].filter(([k]) => !String(f.get(k) || "").trim()).map(([, v]) => v);
      if (miss.length) { err.textContent = "Please add " + (miss.length > 1 ? miss.slice(0, -1).join(", ") + " and " + miss.at(-1) : miss[0]) + " so we can reach you."; return; }
      if (String(f.get("phone")).replace(/\D/g, "").length < 10) { err.textContent = "That phone number looks short. Use 10 digits, area code first."; return; }
      err.textContent = "";
      const ok = document.querySelector(".ok");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=when]").textContent = String(f.get("when")).toLowerCase();
      ok.querySelector("[data-o=what]").textContent = String(f.get("issue")).toLowerCase();
      ok.classList.add("on"); form.hidden = true; ok.focus(); ok.scrollIntoView({ block: "center", behavior: reduce ? "auto" : "smooth" });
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
