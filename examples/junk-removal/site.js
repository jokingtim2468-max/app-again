/* ===== Per-client config: the only block the builder agent edits ===== */
const BIZ = {
  name: "Seagrape Haul & Clear",
  city: "Pensacola",
  area: "Pensacola, Gulf Breeze, Perdido Key and Pace",
  phone: "(555) 555-0123",
  hours: "Mon to Sat, [hours to confirm]. Storm-week hours posted here when they change.",
  demoNote: "Example site for a fictional business. Sample content; not live until approved. Photos: Unsplash and Pexels."
};

{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const pages = [["index.html","Home","home"],["work.html","How we work","work"],["services.html","Services","services"],["book.html","Book a visit","book"],["golive.html","Make it live","golive"]];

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
    <div><b data-biz="name"></b><p>Junk removal for <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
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

  /* ===== booking form: validated in the page; demo never sends ===== */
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
      ok.querySelector("[data-o=what]").textContent = f.get("issue").toLowerCase();
      ok.classList.add("on"); form.hidden = true; ok.scrollIntoView({ block: "center" });
    });
  }
}
