/* ===== Per-client config: the only block to edit for a new business ===== */
const BIZ = {
  name: "Sawgrass Shine Auto Detail",
  short: "Sawgrass Shine",
  city: "Tampa",
  area: "Tampa, St. Petersburg and Clearwater",
  phone: "(813) 555-0147",
  hours: "Call for today's hours. Mobile visits by appointment.",
  demoNote: "Sample site made by Gulfside Studio."
};

{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const links = [["services.html", "Services", "services"], ["work.html", "Work", "work"], ["golive.html", "Make it live", "golive"]];

  /* top bar and footer are shared, so every page stays in sync */
  document.body.insertAdjacentHTML("afterbegin", `
  <header class="top" id="top"><div class="wrap">
    <a class="logo" href="index.html"><span data-biz="short"></span></a>
    <nav class="links" id="links" aria-label="Main">${links.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</nav>
    <a class="tel" href="tel:+${tel}" data-biz="phone"></a>
    <a class="call-m" href="tel:+${tel}">Call</a>
    <a class="btn" href="book.html">Book<span class="lg"> a detail</span></a>
    <button class="menu" type="button" aria-expanded="false" aria-controls="links">Menu</button>
    <i class="progress" aria-hidden="true"></i>
  </div></header>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer><div class="wrap">
    <div><b data-biz="name"></b><p>Hand wash, paint correction and ceramic coating for <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <a href="tel:+${tel}" data-biz="phone"></a></p><p data-biz="hours"></p></div>
  </div></footer>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll('a[href^="tel:"]').forEach(a => a.href = "tel:+" + tel);
  document.title = document.title.replace("{biz}", BIZ.name);

  /* mobile menu */
  const top = document.getElementById("top"), menu = top.querySelector(".menu");
  menu.addEventListener("click", () => { const o = top.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });

  /* reading progress: the red line under the bar */
  const prog = top.querySelector(".progress");
  const onScroll = () => { const max = document.documentElement.scrollHeight - innerHeight;
    prog.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
  addEventListener("scroll", onScroll, { passive: true }); onScroll();

  /* ===== booking form: validated in the page; the demo never sends ===== */
  const form = document.getElementById("bookform");
  if (form) {
    /* add-ons linked from the home page arrive as ?add=coating,pet,... and are ticked here */
    const want = (new URLSearchParams(location.search).get("add") || "").split(",").filter(Boolean);
    form.querySelectorAll("input[name=addon]").forEach(i => { if (want.includes(i.dataset.key)) i.checked = true; });
    const pk = new URLSearchParams(location.search).get("package");
    if (pk) { const r = [...form.querySelectorAll("input[name=package]")].find(i => i.value === pk); if (r) r.checked = true; }

    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err"), ok = document.querySelector(".ok");
      const miss = [["name", "your name"], ["phone", "a phone number"], ["vehicle", "the vehicle"]]
        .filter(([k]) => !String(f.get(k) || "").trim()).map(([, v]) => v);
      if (miss.length) { err.textContent = "Please add " + (miss.length > 1 ? miss.slice(0, -1).join(", ") + " and " + miss.at(-1) : miss[0]) + " so we can confirm the booking."; return; }
      if (String(f.get("phone")).replace(/\D/g, "").length < 10) { err.textContent = "That phone number looks short. Use 10 digits, area code first."; return; }
      if (!f.get("package")) { err.textContent = "Pick a package, or choose Not sure and we will call you."; return; }
      err.textContent = "";
      const pkg = form.querySelector(`input[name=package][value="${f.get("package")}"]`).closest(".opt").querySelector(".nm").textContent;
      const adds = [...form.querySelectorAll("input[name=addon]:checked")].map(i => i.closest(".opt").querySelector(".nm").textContent);
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=what]").textContent = pkg + (adds.length ? ", plus " + adds.join(", ").toLowerCase() : "");
      ok.querySelector("[data-o=when]").textContent = f.get("when") ? "for " + f.get("when") : "for the first slot that suits you";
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
