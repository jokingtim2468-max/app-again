/* ===== Per-client config: the only block the builder agent edits ===== */
const BIZ = {
  name: "Lighthouse Point Generator Co.",
  city: "Tallahassee",
  area: "Tallahassee and the Big Bend",
  phone: "(555) 555-0119",
  hours: "Mon to Sat, 7 am to 6 pm.",
  demoNote: "Sample site made by Gulfside Studio."
};

{
  const page = document.body.dataset.page;
  const tel = BIZ.phone.replace(/\D/g, "");
  const pages = [["index.html", "Home", "home"], ["services.html", "Services", "services"], ["work.html", "How we work", "work"], ["book.html", "Book a visit", "book"]];

  /* top bar and footer are shared, so every page stays in sync */
  document.body.insertAdjacentHTML("afterbegin", `
  <nav class="nav" aria-label="Main"><div class="wrap">
    <a class="logo" href="index.html"><i class="led" aria-hidden="true"></i><span data-biz="name"></span></a>
    <div class="links">${pages.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</div>
    <a class="tel" data-tel data-biz="phone"></a>
    <a class="btn" href="book.html">Get a quote</a>
    <button class="menu" type="button" aria-expanded="false" aria-label="Open menu">Menu</button>
  </div><i class="bar" aria-hidden="true"></i></nav>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer><div class="wrap">
    <div><b data-biz="name"></b><p>Standby and portable backup power for <span data-biz="area"></span>.</p>
      <nav aria-label="Footer"><a href="index.html">Home</a><a href="services.html">Services</a><a href="work.html">How we work</a><a href="book.html">Book a visit</a><a href="golive.html">Go live</a></nav>
      <p class="fine" data-biz="demoNote"></p></div>
    <div><p>Call <a class="tel" data-tel data-biz="phone"></a></p><p data-biz="hours"></p></div>
  </div></footer>
  <div class="callbar"><a class="btn" data-tel data-call></a></div>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:" + tel);
  document.querySelectorAll("[data-call]").forEach(e => e.textContent = "Call " + BIZ.phone);
  document.title = document.title.replace("{biz}", BIZ.name);

  const nav = document.querySelector(".nav"), menu = nav.querySelector(".menu");
  /* solid bar: hides while scrolling down, returns on scroll up; its bottom edge shows reading progress */
  { const bar = nav.querySelector(".bar"); let lastY = scrollY, tick = false;
    const onScroll = () => { tick = false; const y = scrollY, max = document.documentElement.scrollHeight - innerHeight;
      bar.style.transform = `scaleX(${max > 0 ? Math.min(1, y / max) : 0})`;
      if (!nav.classList.contains("open") && !nav.contains(document.activeElement)) nav.classList.toggle("away", y > lastY + 4 && y > 200);
      if (y < lastY - 4 || y < 200) nav.classList.remove("away"); lastY = y; };
    addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
    nav.addEventListener("focusin", () => nav.classList.remove("away")); onScroll(); }
  menu.addEventListener("click", () => { const o = nav.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });

  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ===== home: load meter needle. It springs toward the reading as you scroll down the page ===== */
  const dial = document.querySelector(".dial");
  if (dial) {
    const needle = dial.querySelector(".needle"), fill = dial.querySelector(".fill"), out = document.querySelector("[data-readout]");
    const ARC = Math.PI * 80, TARGET = 58, START = 20;
    let v = 0, vel = 0, last = performance.now(), shown = -1;
    const goal = () => START + (TARGET - START) * Math.min(1, scrollY / (innerHeight * 1.1));
    const draw = val => {
      needle.style.transform = `rotate(${-90 + val / 100 * 180}deg)`;
      fill.style.strokeDasharray = `${val / 100 * ARC} ${ARC}`;
      const r = Math.round(val); if (r !== shown) { out.textContent = r; shown = r; }
    };
    const frame = now => {
      const dt = Math.min(1 / 30, (now - last) / 1000), g = goal(); last = now;
      vel += ((g - v) * 90 - vel * 9) * dt; v += vel * dt;     /* underdamped spring: a small overshoot, then it settles */
      if (Math.abs(g - v) < .02 && Math.abs(vel) < .05) { v = g; vel = 0; }
      draw(v); requestAnimationFrame(frame);
    };
    if (reduce) { draw(goal()); addEventListener("scroll", () => draw(goal()), { passive: true }); }
    else requestAnimationFrame(frame);
  }

  /* ===== sizing: rough running load from ticked appliances (typical sizes, not a quote) ===== */
  const loads = [...document.querySelectorAll("#calc .load input")];
  if (loads.length) {
    const outRun = document.getElementById("res-run"), outPeak = document.getElementById("res-peak"), bar = document.getElementById("res-bar");
    const calc = () => {
      let lo = 0, hi = 0, extra = 0, n = 0;
      loads.forEach(i => { if (!i.checked) return; n++;
        const a = +i.dataset.lo, b = +i.dataset.hi, s = +i.dataset.start;
        lo += a; hi += b; extra = Math.max(extra, s - b); });   /* the biggest motor start sets the peak */
      if (!n) { outRun.textContent = "Tick at least one item"; outPeak.textContent = "Not yet"; bar.style.width = "0"; return; }
      outRun.textContent = `${lo.toFixed(1)} to ${hi.toFixed(1)} kW`;
      outPeak.textContent = `About ${(hi + extra).toFixed(1)} kW`;
      bar.style.width = Math.min(100, hi / 24 * 100) + "%";
    };
    loads.forEach(i => i.addEventListener("change", calc));
    calc();
  }

  /* ===== install log: each step lights as it comes into view ===== */
  const logSteps = [...document.querySelectorAll(".log-list li")];
  if (logSteps.length) {
    if ("IntersectionObserver" in window && !reduce) {
      const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("lit"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -25% 0px" });
      logSteps.forEach(li => io.observe(li));
    } else logSteps.forEach(li => li.classList.add("lit"));
  }

  /* ===== golive: simulated checkout, no payment ===== */
  const agree = document.querySelector("#agree");
  if (agree) {
    const pay = document.querySelector("#pay"), ok = document.querySelector(".golive-ok");
    agree.addEventListener("change", () => { pay.disabled = !agree.checked; });
    pay.addEventListener("click", () => { ok.classList.add("on"); ok.scrollIntoView({ block: "nearest" }); });
  }

  /* ===== booking form: validated in the page; the demo never sends ===== */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const miss = [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]].filter(([k]) => !String(f.get(k) || "").trim()).map(([, v]) => v);
      if (miss.length) { err.textContent = "Please add " + (miss.length > 1 ? miss.slice(0, -1).join(", ") + " and " + miss.at(-1) : miss[0]) + " so we can call you back."; return; }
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
