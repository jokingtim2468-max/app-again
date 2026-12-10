/* ===== Per-client config: the only block to edit for a new business ===== */
const BIZ = {
  name: "Keystone Storm Shutter Co.",
  city: "Naples",
  area: "Naples, Bonita Springs, Marco Island and Estero",
  phone: "(555) 555-0113",
  hours: "Call for today's hours.",
  demoNote: "Sample site made by Gulfside Studio."
};

{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const links = [
    ["index.html", "Home", "home"],
    ["services.html", "Shutter types", "services"],
    ["work.html", "Install steps", "work"]
  ];

  /* top bar and footer are shared, so every page stays in sync */
  document.body.insertAdjacentHTML("afterbegin", `
  <header class="top"><div class="wrap">
    <a class="brand" href="index.html"><span data-biz="name"></span></a>
    <nav class="top-links" id="top-links" aria-label="Main">${links.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</nav>
    <span class="top-tel" data-biz="phone"></span>
    <a class="btn top-book" href="book.html">Book a measure</a>
    <button class="menu" type="button" aria-expanded="false" aria-controls="top-links">Menu</button>
  </div></header>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer class="foot"><div class="wrap">
    <div><p class="foot-name" data-biz="name"></p><p>Hurricane shutters for <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <span class="tel" data-biz="phone"></span></p><p data-biz="hours"></p></div>
  </div></footer>
  ${page === "book" ? "" : '<div class="callbar"><a class="btn" data-tel data-call></a></div>'}`);

  /* phone call bar: stays out of the way of the first screen, shows once the visitor scrolls on */
  const bar = document.querySelector(".callbar");
  if (bar) { const onS = () => bar.classList.toggle("on", scrollY > innerHeight * .8); addEventListener("scroll", onS, { passive: true }); onS(); }

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:" + tel);
  document.querySelectorAll("[data-call]").forEach(e => e.textContent = "Call " + BIZ.phone);
  document.title = document.title.replace("{biz}", BIZ.name);

  /* small screens: the links fold into the Menu button */
  const top = document.querySelector(".top"), menu = top.querySelector(".menu");
  menu.addEventListener("click", () => {
    const open = top.classList.toggle("is-open");
    menu.setAttribute("aria-expanded", String(open));
  });

  /* reveal for blocks below the fold (the home page uses home.js) */
  const ioR = new IntersectionObserver(es => es.forEach(e => {
    if (e.isIntersecting) { e.target.classList.add("in"); ioR.unobserve(e.target); }
  }), { rootMargin: "0px 0px -10% 0px" });
  document.querySelectorAll(".rv").forEach(el => ioR.observe(el));

  /* ===== booking form: validated in the page; the demo never sends ===== */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const miss = [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]]
        .filter(([k]) => !String(f.get(k) || "").trim()).map(([, v]) => v);
      if (miss.length) {
        err.textContent = "Please add " + (miss.length > 1 ? miss.slice(0, -1).join(", ") + " and " + miss.at(-1) : miss[0]) + " so we can reach you.";
        return;
      }
      if (String(f.get("phone")).replace(/\D/g, "").length < 10) {
        err.textContent = "That phone number looks short. Use 10 digits, area code first.";
        return;
      }
      err.textContent = "";
      const ok = document.querySelector(".ok");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=when]").textContent = f.get("when").replace(/^./, c => c.toLowerCase());
      ok.querySelector("[data-o=what]").textContent = f.get("issue").toLowerCase();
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
