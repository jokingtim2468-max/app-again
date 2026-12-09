/* ===== Per-client config: the only block the builder agent edits ===== */
const BIZ = {
  name: "Fairway Cove Carts",
  city: "Ocala",
  area: "Ocala, Belleview and The Villages area",
  phone: "(555) 555-0139",
  hours: "Service calls by appointment.",
  demoNote: "Sample site made by Gulfside Studio."
};

(() => {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const root = document.documentElement;

  /* fill the business details in every place they appear */
  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:" + BIZ.phone.replace(/\D/g, ""));
  document.title = document.title.replace("{biz}", BIZ.name);

  /* top bar: solid, with a reading-progress line along its bottom edge; menu opens the same tabs under 1080px */
  const top = document.querySelector(".top"), menu = top.querySelector(".menu-btn"), meter = top.querySelector(".meter");
  menu.addEventListener("click", () => { const open = top.classList.toggle("open"); menu.setAttribute("aria-expanded", open); });
  let tick = false;
  const onScroll = () => { tick = false; const max = root.scrollHeight - innerHeight;
    meter.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
  addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();

  /* photos are for looking at, not dragging */
  document.addEventListener("dragstart", e => { if (e.target.tagName === "IMG") e.preventDefault(); });

  /* ===== motion: GSAP + ScrollTrigger + Lenis from vendor/. Without GSAP the page is simply fully visible. ===== */
  const split = document.querySelector("[data-split]");
  if (split) {
    const txt = split.textContent.trim(); split.setAttribute("aria-label", txt);
    split.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(" ");
  }
  if (window.gsap && window.ScrollTrigger && !reduce) {
    gsap.registerPlugin(ScrollTrigger);
    root.classList.add("motion");
    if (window.Lenis) {
      const lenis = new Lenis({ lerp: .1 });
      lenis.on("scroll", ScrollTrigger.update);
      gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
    }
    if (split) gsap.from(split.querySelectorAll(".w>span"), { yPercent: 110, duration: 1, ease: "expo.out", stagger: .06, delay: .1 });
    ScrollTrigger.batch(".rv", { start: "top 90%", once: true,
      onEnter: els => gsap.to(els, { opacity: 1, y: 0, duration: .9, ease: "power3.out", stagger: .08 }) });
    addEventListener("load", () => ScrollTrigger.refresh());
  }

  /* ===== booking form: validated in the page, demo never sends ===== */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const miss = [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]].filter(([k]) => !String(f.get(k) || "").trim()).map(([, v]) => v);
      if (miss.length) { err.textContent = "Please add " + (miss.length > 1 ? miss.slice(0, -1).join(", ") + " and " + miss.at(-1) : miss[0]) + " so the shop can reach you."; return; }
      if (String(f.get("phone")).replace(/\D/g, "").length < 10) { err.textContent = "That phone number looks short. Use 10 digits, area code first."; return; }
      err.textContent = "";
      const ok = document.querySelector(".ok");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=when]").textContent = f.get("when").replace(/^./, c => c.toLowerCase());
      ok.querySelector("[data-o=what]").textContent = f.get("issue").toLowerCase();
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
