/* ===== Per-client config: the only block the builder agent edits ===== */
const BIZ = {
  name: "Seagrape Haul & Clear",
  city: "Pensacola",
  area: "Pensacola, Gulf Breeze, Perdido Key and Pace",
  phone: "(555) 555-0123",
  hours: "Hours are confirmed when you book.",
  demoNote: "Sample site made by Gulfside Studio."
};

{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const pages = [["index.html", "Home", "home"], ["work.html", "How we work", "work"], ["services.html", "What we take", "services"], ["book.html", "Book a load", "book"], ["golive.html", "Make it live", "golive"]];

  /* the top bar and footer are shared, so every page stays in sync */
  document.body.insertAdjacentHTML("afterbegin", `
  <header class="topbar" id="topbar">
    <div class="tb-in">
      <a class="tb-brand" href="index.html"><i aria-hidden="true"></i><span data-biz="name"></span></a>
      <nav class="tb-links" aria-label="Main">${pages.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</nav>
      <a class="tb-call" data-tel data-call-top></a>
      <a class="tb-quote" href="book.html">Get a quote</a>
      <button class="tb-menu" type="button" aria-expanded="false" aria-controls="topbar">Menu</button>
    </div>
    <i class="tb-progress" aria-hidden="true"></i>
  </header>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer><div class="foot-in">
    <div><b data-biz="name"></b><p>Junk removal for <span data-biz="area"></span>. Quoted by the truck load before we start.</p><p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <a class="tel" data-tel data-call-foot></a></p></div>
    <div><p data-biz="hours"></p><p><a href="golive.html">Make it live</a></p></div>
  </div></footer>
  <div class="callbar"><a class="btn dark" data-tel data-call></a></div>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:" + tel);
  document.querySelectorAll("[data-call]").forEach(e => e.textContent = "Call " + BIZ.phone);
  document.querySelectorAll("[data-call-top]").forEach(e => e.textContent = BIZ.phone);
  document.querySelectorAll("[data-call-foot]").forEach(e => e.textContent = BIZ.phone);
  document.title = document.title.replace("{biz}", BIZ.name);

  const bar = document.getElementById("topbar"), menu = bar.querySelector(".tb-menu"), prog = bar.querySelector(".tb-progress");
  let tick = false;
  const onScroll = () => { tick = false; const y = scrollY, max = document.documentElement.scrollHeight - innerHeight;
    prog.style.transform = `scaleX(${max > 0 ? Math.min(1, y / max) : 0})`; };
  addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();
  menu.addEventListener("click", () => { const o = bar.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });

  /* blocks fade in as they reach the screen; with JS off everything is visible */
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
  document.querySelectorAll(".rv, .ledger").forEach(el => io.observe(el));

  /* ===== booking form: validated in the page; the demo never sends ===== */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const miss = [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]].filter(([k]) => !String(f.get(k) || "").trim()).map(([, v]) => v);
      if (miss.length) { err.textContent = "Please add " + (miss.length > 1 ? miss.slice(0, -1).join(", ") + " and " + miss.at(-1) : miss[0]) + " so the dispatcher can reach you."; return; }
      if (String(f.get("phone")).replace(/\D/g, "").length < 10) { err.textContent = "That phone number looks short. Use 10 digits, area code first."; return; }
      err.textContent = "";
      const ok = document.querySelector(".ok");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=when]").textContent = f.get("when").replace(/^./, c => c.toLowerCase());
      ok.querySelector("[data-o=what]").textContent = f.get("load").toLowerCase();
      ok.classList.add("on"); form.hidden = true; ok.scrollIntoView({ block: "center" });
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
