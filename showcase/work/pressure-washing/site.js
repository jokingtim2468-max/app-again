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
  name: "Gulfside Pressure Co.",
  city: "Tampa",
  area: "Tampa, Brandon, Clearwater and St. Petersburg",
  phone: "(813) 555-0187",
  hours: "Mon to Sat, 7 am to 6 pm. Photo quotes by text, any time.",
  demoNote: "Example site for a fictional business. Photos: Unsplash, credited in ../../shared/CREDITS.md."
};

/* ===== shared chrome: thin top bar (logo, phone) and footer, so every page matches ===== */
const page = document.body.dataset.page;
const telHref = "tel:+1" + BIZ.phone.replace(/\D/g, "");
const PAGES = [["index.html", "Home", "home"], ["work.html", "How a job goes", "work"], ["services.html", "Services", "services"], ["book.html", "Book a visit", "book"], ["golive.html", "Make it live", "golive"]];
document.body.insertAdjacentHTML("afterbegin", `
<header class="topbar">
  <a class="logo" href="index.html"><i aria-hidden="true"></i><span data-biz="name"></span></a>
  <a class="tel" href="${telHref}" data-biz="phone"></a>
  <i class="meter" aria-hidden="true"></i>
</header>`);
document.body.insertAdjacentHTML("beforeend", `
<footer class="foot"><div class="foot-in">
  <p class="foot-name" data-biz="name"></p>
  <nav aria-label="Pages">${PAGES.map(([h, t, k]) => `<a href="${h}"${k === page ? ' aria-current="page"' : ""}>${t}</a>`).join("")}</nav>
  <p>Pressure washing for <span data-biz="area"></span>. <span data-biz="hours"></span></p>
  <p class="fine" data-biz="demoNote"></p>
</div></footer>`);
document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
document.querySelectorAll("[data-tel]").forEach(e => e.href = telHref);
document.querySelectorAll("[data-call]").forEach(e => e.textContent = "Call " + BIZ.phone);
document.title = document.title.replace("{biz}", BIZ.name);

/* no native image or text drag: a drag across the photo must reach the seam, not start a browser drag */
document.addEventListener("dragstart", e => e.preventDefault());

const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
const hasGsap = typeof gsap !== "undefined";
if (hasGsap) gsap.registerPlugin(ScrollTrigger);

/* smooth scroll (Lenis, driven by the GSAP ticker); off for reduced motion */
if (hasGsap && !reduce) {
  const lenis = new Lenis({ lerp: .1 });
  lenis.on("scroll", ScrollTrigger.update);
  gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
}

/* the bar's bottom edge shows how far down the page you are */
{ const meter = document.querySelector(".meter");
  const onScroll = () => { const max = document.documentElement.scrollHeight - innerHeight; meter.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
  addEventListener("scroll", onScroll, { passive: true }); onScroll(); }

/* plain reveal for blocks below the fold (content shows without JS) */
{ const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -8% 0px" });
  document.querySelectorAll(".rv").forEach(el => io.observe(el)); }

/* headline words rise in (GSAP) */
document.querySelectorAll("[data-split]").forEach(el => {
  const txt = el.textContent.trim(); el.setAttribute("aria-label", txt);
  el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(" ");
  if (hasGsap && !reduce) gsap.from(el.querySelectorAll(".w>span"), { yPercent: 110, duration: 1, ease: "expo.out", stagger: .06, delay: .1 });
});

/* ===== index: price table rows and the city lines ===== */
if (hasGsap && !reduce) {
  ScrollTrigger.batch(".ledger-table tbody tr", { start: "top 88%", once: true,
    onEnter: rows => gsap.from(rows, { x: -28, opacity: 0, stagger: .09, duration: .7, ease: "power3.out" }) });
  ScrollTrigger.batch(".cities li", { start: "top 90%", once: true,
    onEnter: lis => gsap.fromTo(lis, { clipPath: "inset(0 0 0 100%)" }, { clipPath: "inset(0 0 0 0%)", stagger: .1, duration: .8, ease: "expo.out" }) });
}

/* ===== services: each photo drifts a little as its row passes ===== */
if (hasGsap && !reduce) document.querySelectorAll(".surf-photo img").forEach(img =>
  gsap.fromTo(img, { yPercent: -4 }, { yPercent: 4, ease: "none", scrollTrigger: { trigger: img.parentElement, scrub: true } }));

/* ===== work: the rail fills as the steps are read ===== */
if (document.querySelector(".beats")) document.querySelectorAll(".beat").forEach(b => { if (reduce) b.classList.add("on"); });
if (hasGsap && !reduce && document.querySelector(".beats")) {
  gsap.fromTo(".rail-fill", { scaleY: 0 }, { scaleY: 1, ease: "none", scrollTrigger: { trigger: ".beats", start: "top 60%", end: "bottom 75%", scrub: true } });
  document.querySelectorAll(".beat").forEach(b => ScrollTrigger.create({ trigger: b, start: "top 62%",
    onEnter: () => b.classList.add("on"), onLeaveBack: () => b.classList.remove("on") }));
}

/* ===== hero seam: drag it, touch it, or use the arrow keys (Home and End jump to the ends) ===== */
function heroSeam() {
  const stage = document.getElementById("seam-stage"), knob = document.getElementById("seam"), canvas = document.getElementById("dirty");
  if (!stage || !knob) return;
  let p = 50, dragging = false;
  const set = v => { p = Math.max(0, Math.min(100, Math.round(v))); stage.style.setProperty("--p", p + "%");
    knob.setAttribute("aria-valuenow", p); knob.setAttribute("aria-valuetext", p + "% washed"); };
  set(50);
  const at = e => (e.clientX - stage.getBoundingClientRect().left) / stage.getBoundingClientRect().width * 100;
  stage.addEventListener("pointerdown", e => { dragging = true; stage.setPointerCapture(e.pointerId); set(at(e)); });
  stage.addEventListener("pointermove", e => { if (dragging) set(at(e)); });
  const up = () => { dragging = false; };
  stage.addEventListener("pointerup", up); stage.addEventListener("pointercancel", up);
  knob.addEventListener("keydown", e => {
    const step = { ArrowLeft: -2, ArrowRight: 2, ArrowDown: -2, ArrowUp: 2 }[e.key];
    if (step) { set(p + step); e.preventDefault(); }
    else if (e.key === "Home") { set(0); e.preventDefault(); }
    else if (e.key === "End") { set(100); e.preventDefault(); } });

  /* the dirty side: the same photo with real grime and rust laid on the slab, lit by its own light.
     The slab mask was drawn for the 800x600 crop. hero-driveway.jpg is the same 4:3 frame cut from
     the card photo, so the mask scales straight onto it. */
  if (!canvas) return;
  const W = 1244, H = 933;
  const load = s => new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = s; });
  Promise.all(["img/hero-driveway.jpg", "img/driveway-mask.png", "img/grime-oil.webp", "img/rust-stain.webp"].map(load))
    .then(([base, mask, grime, rust]) => {
      const b = document.createElement("canvas"); b.width = W; b.height = H; const bc = b.getContext("2d"); bc.drawImage(base, 0, 0, W, H);
      const m = document.createElement("canvas"); m.width = W; m.height = H; m.getContext("2d", { willReadFrequently: true }).drawImage(mask, 0, 0, W, H);
      m.shade = makeShade(b);
      const box = maskBox(m), out = canvas.getContext("2d");
      out.drawImage(b, 0, 0);
      /* a road film over the slab (dirty concrete is never one flat grey), then the real grime and rust on top */
      const film = document.createElement("canvas"); film.width = W; film.height = H; const fg = film.getContext("2d");
      fg.fillStyle = "rgb(92,84,72)"; fg.fillRect(0, 0, W, H);
      out.globalAlpha = .4; out.drawImage(settle(film, m), 0, 0); out.globalAlpha = 1;
      out.drawImage(settle(stainSheet(rust, W, H, box, [222, 105]), m), 0, 0);
      out.drawImage(settle(stainSheet(grime, W, H, box, [226, 100]), m), 0, 0);
    }).catch(() => { /* no dirty side: the clean photo stays on both halves */ });
}
heroSeam();

/* ===== booking form: checked in the page; the demo never sends ===== */
{ const form = document.getElementById("req");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const check = () => { const f = new FormData(form), bad = {};
        [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]].forEach(([k, v]) => { if (!String(f.get(k) || "").trim()) bad[k] = "Please add " + v + " so we can call you back."; });
        if (!bad.phone && String(f.get("phone")).replace(/\D/g, "").length < 10) bad.phone = "That phone number looks short. Use 10 digits, area code first.";
        return bad; };
      err.textContent = "";
      if (showFieldErrs(form, check)) return;
      const done = document.getElementById("done");
      done.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      done.querySelector("[data-o=what]").textContent = String(f.get("job") || "job").toLowerCase();
      form.hidden = true; done.hidden = false; done.scrollIntoView({ block: "center" });
    });
  }
}
