/* ===== Per-client config: the only block the builder agent edits ===== */
const BIZ = {
  name: "Northside Heating & Air",
  city: "Columbus",
  area: "Columbus, Worthington, Westerville and Dublin",
  phone: "(614) 555-0142",
  hours: "Mon to Sat, 7 am to 7 pm. Emergency line 24/7.",
  startTemp: 94, targetTemp: 70,
  demoNote: "Demo site built for Northside Heating & Air. Sample content; not live until approved. Photos: Unsplash."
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
    <div><b data-biz="name"></b><p>Heating and cooling for <span data-biz="area"></span>.</p><p class="fine" data-biz="demoNote"></p></div>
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

  /* ===== job story: pinned photo + ticket readings follow the step in view ===== */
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

  /* ===== cool-the-room: cursor or finger is the supply vent ===== */
  const box = document.querySelector(".stagebox");
  if (box) {
    const room = box.querySelector("img"), heat = box.querySelector("#heat"), fx = box.querySelector("#fx");
    const hc = heat.getContext("2d"), fc = fx.getContext("2d");
    const tEl = box.querySelector(".t b"), bar = box.querySelector(".meter i"), nudge = box.querySelector(".nudge"), win = box.querySelector(".win");
    let W, H, cooled = 0, done = false, start = 0, parts = [], last = null, mT = 0;
    const DPR = Math.min(devicePixelRatio || 1, 2);
    const paint = () => {
      const r = box.getBoundingClientRect(); W = r.width; H = r.height;
      for (const c of [heat, fx]) { c.width = W * DPR; c.height = H * DPR; c.getContext("2d").setTransform(DPR, 0, 0, DPR, 0, 0); }
      const g = hc.createLinearGradient(0, 0, 0, H); g.addColorStop(0, "rgba(226,85,43,.62)"); g.addColorStop(1, "rgba(240,150,60,.5)");
      hc.globalCompositeOperation = "source-over"; hc.fillStyle = g; hc.fillRect(0, 0, W, H);
      heat.style.opacity = 1; cooled = 0; done = false; shown = 0; start = count() || 1; win.classList.remove("on");
    };
    const count = () => { const d = hc.getImageData(0, 0, heat.width, heat.height).data; let hot = 0; for (let i = 3; i < d.length; i += 64) if (d[i] > 50) hot++; return hot; };
    const measure = () => { cooled = Math.min(1, 1 - count() / start); update(); };
    let shown = 0, lastT = null;
    const update = () => { if (Math.min(1, cooled / .6) >= 1 && !done) { done = true; } };
    const render = dt => {
      const goal = done ? 1 : Math.min(1, cooled / .6);
      shown += (goal - shown) * (1 - Math.exp(-dt / 140));       // frame-rate independent ease
      if (Math.abs(goal - shown) < .001) shown = goal;
      const T = Math.round(BIZ.startTemp - (BIZ.startTemp - BIZ.targetTemp) * shown);
      if (T !== lastT) { tEl.textContent = T; lastT = T; }
      bar.style.transform = `scaleX(${shown})`;
      heat.style.opacity = shown < .45 ? 1 : Math.max(0, 1 - (shown - .45) / .55);   // leftover heat fades with progress
      const k = 1 - shown;
      room.style.filter = `sepia(${.5 * k}) saturate(${1 + .45 * k}) hue-rotate(${-12 * k}deg)`;
      if (done && shown > .995 && !win.classList.contains("on")) { win.classList.add("on"); hc.clearRect(0, 0, W, H); }
    };
    const blow = (x, y) => {
      if (done) return;
      const r = Math.max(44, W * .09), g = hc.createRadialGradient(x, y, 0, x, y, r);
      g.addColorStop(0, "rgba(0,0,0,.85)"); g.addColorStop(1, "rgba(0,0,0,0)");
      hc.globalCompositeOperation = "destination-out"; hc.fillStyle = g; hc.beginPath(); hc.arc(x, y, r, 0, 7); hc.fill();
      /* small motes about 10px (0.1 in) behind the cursor, gone in ~0.3 s */
      const m = Math.hypot(vx, vy) || 1, bx = x - vx / m * 10, by = y - vy / m * 10;
      if (Math.random() < .7) parts.push({ x: bx + (Math.random() - .5) * 6, y: by + (Math.random() - .5) * 6,
        vx: -vx / m * .4 + (Math.random() - .5) * .3, vy: -vy / m * .4 + (Math.random() - .5) * .3, r: 3 + Math.random() * 3, l: 1, d: .05 + Math.random() * .02 });
      if (!mT) mT = setTimeout(() => { mT = 0; measure(); }, 60);
    };
    const pos = e => { const r = heat.getBoundingClientRect(), p = e.touches ? e.touches[0] : e; return [p.clientX - r.left, p.clientY - r.top]; };
    let vx = 0, vy = 0;
    const move = e => {
      const [x, y] = pos(e);
      if (last) { vx = x - last[0]; vy = y - last[1]; }
      if (last) { const dx = x - last[0], dy = y - last[1], n = Math.ceil(Math.hypot(dx, dy) / 10); for (let i = 1; i <= n; i++) blow(last[0] + dx * i / n, last[1] + dy * i / n); } else blow(x, y);
      last = [x, y]; nudge.style.opacity = 0; if (e.touches) e.preventDefault();
    };
    heat.addEventListener("pointermove", move);
    heat.addEventListener("touchmove", move, { passive: false });
    heat.addEventListener("pointerleave", () => last = null);
    heat.addEventListener("touchend", () => last = null);
    box.querySelector(".reset").addEventListener("click", paint);
    /* one soft radial sprite, reused for every dust mote */
    const dust = document.createElement("canvas"); dust.width = dust.height = 64;
    { const d = dust.getContext("2d"), g = d.createRadialGradient(32, 32, 0, 32, 32, 32);
      g.addColorStop(0, "rgba(240,250,255,.85)"); g.addColorStop(.45, "rgba(210,238,252,.35)"); g.addColorStop(1, "rgba(205,236,250,0)");
      d.fillStyle = g; d.fillRect(0, 0, 64, 64); }
    let prev = performance.now();
    const frame = now => {
      const dt = Math.min(64, now - prev); prev = now; const f = dt / 16.7;
      fc.clearRect(0, 0, W, H);
      for (const p of parts) {
        p.vx *= Math.pow(.97, f); p.vy *= Math.pow(.97, f); p.x += p.vx * f; p.y += p.vy * f; p.r += .04 * f; p.l -= p.d * f;
        const a = Math.max(0, p.l); fc.globalAlpha = a * a * (3 - 2 * a);        // smoothstep fade
        fc.drawImage(dust, p.x - p.r, p.y - p.r, p.r * 2, p.r * 2);
      }
      fc.globalAlpha = 1; parts = parts.filter(p => p.l > 0); if (parts.length > 120) parts.splice(0, parts.length - 120);
      render(dt); requestAnimationFrame(frame);
    };
    const ro = new ResizeObserver(paint); ro.observe(box);
    requestAnimationFrame(frame);
  }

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
