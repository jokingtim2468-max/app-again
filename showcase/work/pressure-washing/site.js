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

/* no native image or text drag: a drag across the photo must reach the seam and the game, not start a browser drag */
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
     The slab mask was drawn for the 800x600 game crop. hero-driveway.jpg is the same 4:3 frame cut from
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

/* ===== Wash the slab: the game, its payoff and the before/after slider ===== */
function washGame() {
  const game = document.getElementById("play"), root = document.getElementById("service-game"), payoff = document.getElementById("payoff");
  if (!game || !root || typeof ServiceGame !== "function") return;
  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const assets = Promise.all(["img/driveway-game.jpg", "img/driveway-mask.png", "img/grime-oil.webp", "img/rust-stain.webp"].map(load))
    .then(([base, mask, grime, rust]) => ({ base, mask, grime, rust }));
  let started = false, snap = null;

  /* a tinted copy of the grime photo, used for the mildew along the curb */
  const mildewTexture = img => { const c = document.createElement("canvas"); c.width = img.width; c.height = img.height; const g = c.getContext("2d");
    g.drawImage(img, 0, 0); g.globalCompositeOperation = "multiply"; g.fillStyle = "rgb(168,172,160)"; g.fillRect(0, 0, c.width, c.height); return c; };

  /* the "before" picture for the slider: base + every grime layer as it was at the start of this play */
  const takeSnapshot = () => { snap = document.createElement("canvas"); snap.width = 800; snap.height = 600;
    const g = snap.getContext("2d"); root.querySelectorAll(".sg-base, .sg-layer").forEach(c => g.drawImage(c, 0, 0)); };

  const showPayoff = () => {
    const box = payoff.querySelector(".ba"), before = payoff.querySelector(".ba-before"), handle = payoff.querySelector(".ba-handle");
    before.replaceChildren(); if (snap) { const c = snap.cloneNode(); c.getContext("2d").drawImage(snap, 0, 0); before.appendChild(c); }
    let p = 50; const set = v => { p = Math.max(0, Math.min(100, v)); before.style.clipPath = `inset(0 ${100 - p}% 0 0)`; handle.style.left = p + "%"; box.setAttribute("aria-valuenow", Math.round(p)); };
    set(50);
    box.onpointerdown = e => { box.setPointerCapture(e.pointerId); const mv = ev => { const r = box.getBoundingClientRect(); set((ev.clientX - r.left) / r.width * 100); };
      mv(e); box.onpointermove = mv; box.onpointerup = box.onpointercancel = () => { box.onpointermove = null; }; };
    box.onkeydown = e => { if (e.key === "ArrowLeft") { set(p - 5); e.preventDefault(); } if (e.key === "ArrowRight") { set(p + 5); e.preventDefault(); } };
    payoff.hidden = false; if (hasGsap && !reduce) gsap.from(payoff, { opacity: 0, y: 20, duration: .6, ease: "power3.out" });
  };

  const start = () => {
    if (started) return; started = true;
    assets.then(a => {
      const mildewTex = mildewTexture(a.grime);
      ServiceGame({ root, label: "Driveway: wand the grime, rust and mildew off the slab", W: 800, H: 600, reduce,
        drawBase: photoBase(a.base), drawMask: imageMask(a.mask),
        stages: drivewayStages({ grime: [a.grime], rust: [a.rust], mildewTex }),
        doneText: "Clean to the concrete. Drag the slider to compare.",
        onDone: () => showPayoff() });
      takeSnapshot();                       // the layers exist now, before any stroke
      /* "Play again" restarts the engine with new random grime: take a new "before" and hide the payoff */
      root.querySelector(".sg-do").addEventListener("click", () => {
        if (root.querySelector(".sg-stage").dataset.stage === "0") { takeSnapshot(); payoff.hidden = true; } });
      if (hasGsap) ScrollTrigger.refresh();
    }).catch(e => { console.error(e); root.innerHTML = '<p class="game-load">The driveway game could not load. Use the quote button below instead.</p>'; });
  };
  /* lazy start: when the game is on screen */
  new IntersectionObserver((es, io) => es.forEach(e => { if (e.isIntersecting) { io.disconnect(); start(); } }), { rootMargin: "0px 0px 40% 0px" }).observe(root);
}
washGame();

/* ===== booking form: checked in the page; the demo never sends ===== */
{ const form = document.getElementById("req");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const miss = [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]].filter(([k]) => !String(f.get(k) || "").trim()).map(([, v]) => v);
      if (miss.length) { err.textContent = "Please add " + (miss.length > 1 ? miss.slice(0, -1).join(", ") + " and " + miss.at(-1) : miss[0]) + " so we can call you back."; return; }
      if (String(f.get("phone")).replace(/\D/g, "").length < 10) { err.textContent = "That phone number looks short. Use 10 digits, area code first."; return; }
      err.textContent = "";
      const done = document.getElementById("done");
      done.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      done.querySelector("[data-o=what]").textContent = String(f.get("job") || "job").toLowerCase();
      form.hidden = true; done.hidden = false; done.scrollIntoView({ block: "center" });
    });
  }
}
