/* field-level form errors: message inside the field's wrapper, aria-invalid + aria-describedby, cleared once fixed */
function setFieldErr(el, msg) {
  const id = (el.form && el.form.id ? el.form.id + "-" : "") + el.name + "-err", wrap = el.closest("label, .field") || el.parentElement;
  let m = document.getElementById(id);
  if (msg) {
    if (!m) { m = document.createElement("span"); m.id = id; m.className = "field-err"; wrap.appendChild(m); }
    m.textContent = msg; el.setAttribute("aria-invalid", "true"); el.setAttribute("aria-describedby", id);
  } else { if (m) m.remove(); el.removeAttribute("aria-invalid"); el.removeAttribute("aria-describedby"); }
}
function showFieldErrs(form, check) {
  const bad = check(); let first = null;
  form.querySelectorAll('[aria-invalid="true"]').forEach(el => { if (!bad[el.name]) setFieldErr(el, ""); });
  Object.keys(bad).forEach(k => { const el = form.elements[k]; if (el && el.name) { setFieldErr(el, bad[k]); first = first || el; } });
  if (!form.dataset.liveErr) {
    form.dataset.liveErr = "1";
    const re = e => { const el = e.target; if (el.getAttribute && el.getAttribute("aria-invalid") === "true") setFieldErr(el, check()[el.name] || ""); };
    form.addEventListener("input", re); form.addEventListener("change", re);
  }
  if (first) first.focus();
  return !!first;
}
/* ===== Per-client config: the only block the builder agent edits ===== */
const BIZ = {
  name: "Cypress Line Plumbing",
  city: "Orlando",
  area: "Orlando, Winter Park, Kissimmee and Sanford",
  phone: "(555) 555-0117",
  hours: "Mon to Sat, 7 am to 7 pm. Emergency line 24/7.",
  demoNote: "Example site for a fictional business. Photos: Pexels and Unsplash (see ../../shared/CREDITS.md)."
};

(() => {
  const page = document.body.dataset.page;
  const tel = "+1" + BIZ.phone.replace(/\D/g, "");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const links = [["services.html", "Services", "services"], ["work.html", "How a call goes", "work"], ["golive.html", "Make it live", "golive"]];

  /* top bar and bottom call bar are shared so every page stays in step */
  document.body.insertAdjacentHTML("afterbegin", `
  <header class="top"><div class="wrap">
    <a class="logo" href="index.html"><i aria-hidden="true"></i><span data-biz="name"></span></a>
    <nav class="links" aria-label="Main">${links.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</nav>
    <a class="tel" href="${"tel:" + tel}" data-biz-tel>${BIZ.phone}</a>
    <a class="btn book" href="book.html">Book a visit</a>
    <button class="menu" type="button" aria-expanded="false" aria-controls="navlinks">Menu</button>
  </div></header>`);
  document.body.insertAdjacentHTML("beforeend", `
  <footer class="foot"><div class="wrap foot-grid">
    <div><b data-biz="name"></b><p>Plumbing for <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
    <div><b>Call the dispatcher</b><p><a href="${"tel:" + tel}" data-biz-tel>${BIZ.phone}</a></p><p data-biz="hours"></p></div>
    <div><b>Pages</b><p><a href="services.html">Services</a><br><a href="work.html">How a call goes</a><br><a href="book.html">Book a visit</a></p></div>
  </div></footer>
  <div class="callbar" role="region" aria-label="Call us"><span>Water emergency?</span><a class="call" href="${"tel:" + tel}" data-tel>Call ${BIZ.phone}</a></div>`);

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-biz-tel]").forEach(e => e.textContent = BIZ.phone);
  document.querySelectorAll("[data-tel]").forEach(e => e.setAttribute("href", "tel:" + tel));
  document.title = document.title.replace("{biz}", BIZ.name);

  /* mobile menu */
  const top = document.querySelector(".top"), menu = top.querySelector(".menu"), navlinks = top.querySelector(".links");
  navlinks.id = "navlinks";
  menu.addEventListener("click", () => { const o = top.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });

  /* ===== triage: the chosen problem opens its own do-this-now steps ===== */
  const cases = document.querySelectorAll(".pick-btn");
  if (cases.length) {
    const panels = document.querySelectorAll("[data-case-panel]");
    cases.forEach(btn => btn.addEventListener("click", () => {
      cases.forEach(b => b.setAttribute("aria-pressed", b === btn));
      panels.forEach(p => { p.hidden = p.dataset.casePanel !== btn.dataset.case; });
    }));
  }

  /* ===== before we arrive: count the ticks ===== */
  const ticks = document.querySelectorAll(".ticks input"), count = document.querySelector("[data-count]");
  if (ticks.length && count) {
    const update = () => { const n = [...ticks].filter(t => t.checked).length; count.textContent = `${n} of ${ticks.length} done`; };
    ticks.forEach(t => t.addEventListener("change", update)); update();
  }

  /* ===== booking form: validated in the page; the demo never sends ===== */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const check = () => { const f = new FormData(form), bad = {};
        [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]].forEach(([k, v]) => { if (!String(f.get(k) || "").trim()) bad[k] = "Please add " + v + " so the dispatcher can reach you."; });
        if (!bad.phone && String(f.get("phone")).replace(/\D/g, "").length < 10) bad.phone = "That phone number looks short. Use 10 digits, area code first.";
        return bad; };
      err.textContent = "";
      if (showFieldErrs(form, check)) return;
      const ok = document.querySelector(".ok");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=when]").textContent = f.get("when").replace(/^./, c => c.toLowerCase());
      ok.querySelector("[data-o=what]").textContent = String(f.get("issue")).toLowerCase();
      ok.classList.add("on"); form.hidden = true; ok.scrollIntoView({ block: "center", behavior: reduce ? "auto" : "smooth" });
    });
  }

  /* ===== make it live: simulated checkout (no card, no money) ===== */
  const gl = document.getElementById("v-choose");
  if (gl) {
    const P = { std: { name: "Setup paid in full", lines: [["Website setup", "Price confirmed with you before launch"], ["Monthly care (starts in 30 days)", "Price confirmed with you before launch"]], today: "Price confirmed with you before launch" },
                 year: { name: "50% deposit", lines: [["Deposit (50% of setup)", "Price confirmed with you before launch"], ["Due at launch", "Price confirmed with you before launch"], ["Monthly care (from launch)", "Price confirmed with you before launch"]], today: "Price confirmed with you before launch" },
                 own: { name: "3 monthly payments", lines: [["Payment 1 of 3", "Price confirmed with you before launch"], ["Payments 2 and 3", "Price confirmed with you before launch"], ["Monthly care (from launch)", "Price confirmed with you before launch"]], today: "Price confirmed with you before launch" } };
    const $ = s => document.querySelector(s), plan = () => document.querySelector("[name=plan]:checked").value;
    const lineRows = (el, p) => { el.textContent = ""; for (const [a, b] of [...p.lines, ["Due today", p.today]]) {
        const d = document.createElement("div"); d.className = "line" + (a === "Due today" ? " tot" : "");
        const x = document.createElement("span"), y = document.createElement("span"); x.textContent = a; y.textContent = b; d.append(x, y); el.append(d); } };
    const draw = () => lineRows($("#lines"), P[plan()]);
    document.querySelectorAll("[name=plan]").forEach(r => r.addEventListener("change", draw));
    $("#agree").addEventListener("change", e => $("#pay").disabled = !e.target.checked);
    const show = id => { document.querySelectorAll(".step-view").forEach(v => v.classList.toggle("on", v.id === id)); scrollTo({ top: 0, behavior: reduce ? "auto" : "smooth" }); };
    $("#pay").addEventListener("click", () => {
      show("v-handoff"); const steps = document.querySelectorAll(".track div"); steps.forEach(s => s.classList.remove("done"));
      steps.forEach((s, i) => setTimeout(() => s.classList.add("done"), 700 + i * 650));
      setTimeout(() => { $("#r-plan").textContent = P[plan()].name; lineRows($("#r-lines"), P[plan()]); show("v-done"); }, 700 + steps.length * 650 + 500);
    });
    $("#again").addEventListener("click", () => { $("#agree").checked = false; $("#pay").disabled = true; show("v-choose"); });
    draw();
  }

  /* ===== motion (GSAP + Lenis from vendor/). Off under reduced motion; content is visible without it. ===== */
  if (!window.gsap || !window.ScrollTrigger) return;
  gsap.registerPlugin(ScrollTrigger);
  if (!reduce && window.Lenis) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }
  document.documentElement.classList.add("motion");

  /* headline words rise in once */
  document.querySelectorAll("[data-split]").forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute("aria-label", txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(" ");
    if (!reduce) gsap.from(el.querySelectorAll(".w>span"), { yPercent: 110, duration: .9, ease: "expo.out", stagger: .05, delay: .1 });
  });
  if (!reduce) gsap.utils.toArray("[data-reveal]").forEach(el => {
    gsap.fromTo(el, { opacity: 0, y: 28 }, { opacity: 1, y: 0, duration: .8, ease: "power3.out", scrollTrigger: { trigger: el, start: "top 90%", once: true } });
  });

  /* the service sheet fills with water as you read down it */
  const flow = document.querySelector(".flow"), sheet = document.querySelector(".lines");
  if (flow && sheet && !reduce) {
    gsap.fromTo(flow, { scaleY: 0 }, { scaleY: 1, ease: "none", scrollTrigger: { trigger: sheet, start: "top 75%", end: "bottom 60%", scrub: true } });
  }
  addEventListener("load", () => ScrollTrigger.refresh());
})();
