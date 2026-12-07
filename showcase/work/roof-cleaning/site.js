/* Per-client config and the shared page code: top bar, footer, call bar, reveals, before and after slider, booking form. */

/* ===== Per-client config: the only block the builder agent edits ===== */
const BIZ = {
  name: "Tidewater Roof Wash Co.",
  city: "Sarasota",
  area: "Sarasota, Siesta Key, Lakewood Ranch and Venice",
  phone: "(555) 555-0109",
  hours: "Mon to Sat, 7 am to 5 pm. [Confirm service hours with the owner.]",
  demoNote: "Example site for a fictional business. Photos: Pexels and Unsplash (see ../../shared/CREDITS.md)."
};

{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const pages = [["index.html", "Home", "home"], ["services.html", "Services", "services"], ["work.html", "The wash", "work"], ["book.html", "Estimate", "book"], ["golive.html", "Go live", "golive"]];

  /* top bar and footer are shared, so every page stays in sync */
  document.body.insertAdjacentHTML("afterbegin", `
  <nav class="topbar" aria-label="Main"><div class="wrap">
    <a class="logo" href="index.html"><i aria-hidden="true"></i><span data-biz="name"></span></a>
    <div class="links">${pages.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</div>
    <span class="tel" data-biz="phone"></span>
    <a class="btn" href="book.html">Free estimate</a>
    <button class="menu" type="button" aria-expanded="false" aria-label="Open the menu">Menu</button>
    <i class="bar" aria-hidden="true"></i>
  </div></nav>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer class="foot"><div class="wrap">
    <div><b data-biz="name"></b><p>Soft-wash roof cleaning for <span data-biz="area"></span>.</p><p>Licence and insurance: [to be added by the owner].</p><p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <a href="tel:${tel}" data-biz="phone"></a></p><p data-biz="hours"></p></div>
  </div></footer>
  <div class="callbar"><a class="btn" data-tel data-call></a></div>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:" + tel);
  document.querySelectorAll("[data-call]").forEach(e => e.textContent = "Call " + BIZ.phone);
  document.title = document.title.replace("{biz}", BIZ.name);

  /* photos used by drags or the game are not draggable */
  document.querySelectorAll("img").forEach(i => i.draggable = false);
  document.addEventListener("dragstart", e => { if (e.target.tagName === "IMG") e.preventDefault(); });

  /* reading progress along the bottom edge of the top bar */
  const nav = document.querySelector(".topbar"), menu = nav.querySelector(".menu"), bar = nav.querySelector(".bar");
  let tick = false;
  const onScroll = () => { tick = false; const max = document.documentElement.scrollHeight - innerHeight;
    bar.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
  addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();
  menu.addEventListener("click", () => { const o = nav.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });

  /* gentle reveal for blocks below the fold (only runs with JavaScript on) */
  const ioR = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); ioR.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
  document.querySelectorAll(".rv").forEach(el => ioR.observe(el));

  /* before and after: a native range input drives the wipe, so keyboard and touch both work */
  document.querySelectorAll("[data-compare]").forEach(box => {
    const range = box.querySelector("input[type=range]");
    const set = () => box.style.setProperty("--pos", range.value + "%");
    range.addEventListener("input", set); set();
  });

  /* booking form: validated in the page; the demo never sends */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const miss = [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]].filter(([k]) => !String(f.get(k) || "").trim()).map(([, v]) => v);
      if (miss.length) { err.textContent = "Please add " + (miss.length > 1 ? miss.slice(0, -1).join(", ") + " and " + miss.at(-1) : miss[0]) + " so the office can reach you."; return; }
      if (String(f.get("phone")).replace(/\D/g, "").length < 10) { err.textContent = "That phone number looks short. Use 10 digits, area code first."; return; }
      err.textContent = "";
      const ok = document.querySelector(".sent");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=when]").textContent = f.get("when").replace(/^./, c => c.toLowerCase());
      ok.querySelector("[data-o=what]").textContent = String(f.get("issue")).toLowerCase();
      ok.classList.add("on"); form.hidden = true; ok.scrollIntoView({ block: "center" });
    });
  }
}
