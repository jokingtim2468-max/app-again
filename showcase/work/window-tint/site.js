/* Per-client config: the only block to edit for a new business */
const BIZ = {
  name: "Sunshield Coast Tint",
  city: "West Palm Beach",
  area: "West Palm Beach, Lake Worth and Palm Beach Gardens",
  phone: "(555) 555-0133",
  hours: "Mon to Sat, 8 am to 6 pm. [placeholder: confirm hours]",
  demoNote: "Example site for a fictional business. Photos: Unsplash, credited in ../../shared/CREDITS.md."
};

{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const links = [["services.html", "Films and law", "services"], ["work.html", "How we install", "work"], ["index.html#play", "Pick a film", "home"], ["golive.html", "Make it live", "golive"]];

  /* top bar and footer are shared so every page stays in sync; there is no bottom bar on the phone */
  document.body.insertAdjacentHTML("afterbegin", `
  <nav class="top" aria-label="Main">
    <div class="top-in">
      <a class="mark" href="index.html" aria-label="${BIZ.name}, home">SC</a>
      <a class="word" href="index.html" data-biz="name"></a>
      <div class="top-links">${links.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</div>
      <a class="top-tel" data-tel></a>
      <a class="top-book" href="book.html">Book<span>&nbsp;a tint</span></a>
      <button class="menu-btn" type="button" aria-expanded="false" aria-controls="drawer">Menu</button>
      <div class="drawer" id="drawer">${links.map(([h, t]) => `<a href="${h}">${t}</a>`).join("")}<a class="drawer-tel" data-tel></a></div>
      <i class="top-prog" aria-hidden="true"></i>
    </div>
  </nav>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer class="foot"><div class="wrap foot-in">
    <div><b data-biz="name"></b><p class="fine">Window film for cars, homes and offices in <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <a data-tel></a></p><p class="fine" data-biz="hours"></p></div>
    <div><p><a href="book.html">Book a tint</a></p><p><a href="services.html">Florida light limits</a></p></div>
  </div></footer>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => { e.href = "tel:" + tel; e.textContent = BIZ.phone; });
  document.title = document.title.replace("{biz}", BIZ.name);

  const nav = document.querySelector(".top"), menu = nav.querySelector(".menu-btn"), prog = nav.querySelector(".top-prog");
  /* reading progress on the bar's bottom edge */
  let tick = false;
  const onScroll = () => { tick = false; const max = document.documentElement.scrollHeight - innerHeight;
    prog.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
  addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();
  menu.addEventListener("click", () => { const o = nav.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });

  /* booking form: validated in the page; the demo never sends anything */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const miss = [["name", "your name"], ["phone", "a phone number"], ["car", "the car or window"]].filter(([k]) => !String(f.get(k) || "").trim()).map(([, v]) => v);
      if (miss.length) { err.textContent = "Please add " + (miss.length > 1 ? miss.slice(0, -1).join(", ") + " and " + miss.at(-1) : miss[0]) + "."; return; }
      if (String(f.get("phone")).replace(/\D/g, "").length < 10) { err.textContent = "That phone number looks short. Use 10 digits, area code first."; return; }
      err.textContent = "";
      const ok = document.querySelector(".ok-box");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.classList.add("on"); form.hidden = true; ok.scrollIntoView({ block: "center" });
    });
  }
}
