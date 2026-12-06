/* ===== Per-client config: the only block the builder agent edits ===== */
const BIZ = {
  name: "Palmetto Ridge Lawn Co.",
  city: "Lakeland",
  area: "Lakeland, Winter Haven and Plant City",
  phone: "(555) 555-0148",
  hours: "Mon to Sat, 7 am to 6 pm. Storm line [placeholder].",
  demoNote: "Example site for a fictional business. Photos: Unsplash and Pexels."
};

{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const pages = [["index.html","Home","home"],["work.html","How we work","work"],["services.html","Plans","services"],["book.html","Book a visit","book"],["golive.html","Make it live","golive"]];

  /* nav + footer are shared, so every page stays in sync */
  document.body.insertAdjacentHTML("afterbegin", `
  <nav class="nav" aria-label="Main"><div class="wrap">
    <a class="logo" href="index.html"><i></i><span data-biz="name"></span></a>
    <div class="links">${pages.map(([h,t,k]) => `<a href="${h}"${k===page?' aria-current="page"':""}>${t}</a>`).join("")}</div>
    <span class="tel" data-biz="phone"></span>
    <a class="btn" href="book.html">Book a visit</a>
    <button class="menu" type="button" aria-expanded="false">Menu</button>
  </div><i class="bar" aria-hidden="true"></i></nav>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer><div class="wrap">
    <div><b data-biz="name"></b><p>Lawn care for <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <span class="tel" data-biz="phone"></span></p><p data-biz="hours"></p></div>
  </div></footer>
  <div class="callbar"><a class="btn" data-tel data-call></a></div>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:" + tel);
  document.querySelectorAll("[data-call]").forEach(e => e.textContent = "Call " + BIZ.phone);
  document.title = document.title.replace("{biz}", BIZ.name);

  const nav = document.querySelector(".nav"), menu = nav.querySelector(".menu");
  /* solid bar: hides while scrolling down, comes back on scroll up; its bottom edge shows reading progress */
  { const bar = nav.querySelector(".bar"); let lastY = scrollY, tick = false;
    const onScroll = () => { tick = false; const y = scrollY, max = document.documentElement.scrollHeight - innerHeight;
      bar.style.transform = `scaleX(${max > 0 ? Math.min(1, y / max) : 0})`;
      if (!nav.classList.contains("open") && !nav.contains(document.activeElement)) nav.classList.toggle("away", y > lastY + 4 && y > 200);
      if (y < lastY - 4 || y < 200) nav.classList.remove("away"); lastY = y; };
    addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
    nav.addEventListener("focusin", () => nav.classList.remove("away")); onScroll(); }
  menu.addEventListener("click", () => { const o = nav.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });

  /* gentle reveal for blocks below the fold */
  const ioR = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); ioR.unobserve(e.target); } }), { rootMargin: "0px 0px -10% 0px" });
  document.querySelectorAll(".rv").forEach(el => ioR.observe(el));

  /* ===== mowing visit story: pinned photo + readings follow the step in view ===== */
  const story = document.querySelector(".story");
  if (story) {
    const steps = [...story.querySelectorAll(".step")], imgs = [...story.querySelectorAll(".pin img")];
    const tk = story.querySelector(".ticket");
    const show = i => {
      steps.forEach((s, k) => s.classList.toggle("on", k === i));
      imgs.forEach((m, k) => m.classList.toggle("on", k === i));
      const d = steps[i].dataset;
      tk.innerHTML = [["Time", d.time], ["Reading", d.read], ["Status", d.stat]].map(([a, b]) => `<div><span>${a}</span><b></b></div>`).join("");
      [d.time, d.read, d.stat].forEach((v, k) => tk.querySelectorAll("b")[k].textContent = v);
    };
    const ioS = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) show(steps.indexOf(e.target)); }), { rootMargin: "-45% 0px -45% 0px" });
    steps.forEach(s => ioS.observe(s));
    show(0);
  }

  /* ===== booking form: demo only, nothing is sent ===== */
  const form = document.getElementById("bookform");
  if (form) {
    const ok = document.querySelector(".ok"), err = form.querySelector(".err");
    form.addEventListener("submit", e => {
      e.preventDefault(); const f = new FormData(form), name = (f.get("name") || "").trim(), phone = (f.get("phone") || "").replace(/\D/g, "");
      if (!name || phone.length < 10) { err.textContent = "Add your name and a 10-digit phone number so we can call you back."; return; }
      err.textContent = ""; ok.querySelector('[data-o="name"]').textContent = name.split(" ")[0];
      ok.querySelector('[data-o="when"]').textContent = f.get("when"); ok.querySelector('[data-o="what"]').textContent = f.get("issue").toLowerCase();
      ok.classList.add("on"); form.hidden = true; });
  }
}
