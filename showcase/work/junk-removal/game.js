/* "Clear the garage yourself": sort the items -> load the truck -> sweep the floor.
   Uses ServiceGame (service-game.js) for the sweep step. Mouse, touch, keyboard, "Skip to the result" and "Play again". */
(() => {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const fx = document.getElementById("gm"); if (!fx) return;
  const panes = fx.querySelectorAll(".gm-pane"), lis = document.querySelectorAll(".gm-track li");
  const done = fx.querySelector(".gm-done"), skip = fx.querySelector(".gm-skip");
  const hint = fx.querySelector('[data-pane="0"] .gm-hint'), dotsEl = document.getElementById("gm-dots"), listEl = document.getElementById("gm-list");
  const tray = document.getElementById("gm-tray"), selname = document.getElementById("gm-selname");
  const bedEl = document.getElementById("gm-deck"), loadEl = document.getElementById("gm-loadlist"), meter = document.getElementById("gm-meter");
  const ld = document.getElementById("gm-ld"), clock = document.getElementById("gm-clock");
  const BIN = { donate: "Donate", recycle: "Recycle", haul: "Haul away" };
  /* each item sits at a fixed spot on the real garage photo (x, y in % of the image); bin = the right answer */
  const ITEMS = {
    tote:      { name: "Clear tote of clothes",      bin: "donate",  x: 38, y: 66, why: "Clothes in good shape go to a donation drop-off." },
    frame:     { name: "Wood picture frame",         bin: "donate",  x: 56, y: 38, why: "Frames in good shape sell or go to a donation drop-off." },
    wicker:    { name: "Wicker basket with decor",   bin: "donate",  x: 68, y: 50, why: "Decor in good shape goes to a donation drop-off." },
    mesh:      { name: "Wire mesh basket",           bin: "recycle", x: 46, y: 84, why: "Metal goes to scrap recycling, not the landfill." },
    wire:      { name: "Black wire basket",          bin: "recycle", x: 30, y: 86, why: "Metal goes to scrap recycling." },
    cardboard: { name: "Stack of cardboard boxes",   bin: "recycle", x: 6,  y: 80, why: "Flatten the boxes and recycle the cardboard." },
    chair:     { name: "Kids' plastic potty chair",  bin: "haul",    x: 14, y: 62, why: "Worn plastic that no charity will take goes on the truck." },
    duffel:    { name: "Old duffel bag",             bin: "haul",    x: 45, y: 48, why: "A worn-out bag with no resale value goes on the truck." }
  };
  /* the sweep mask: the empty floor of the shed photo, in the game's 800 x 533 pixels */
  const FLOOR = [[0,440],[100,398],[250,332],[300,302],[560,302],[585,348],[640,352],[755,384],[800,410],[800,533],[0,533]];
  const pick = (arr, n) => { const a = arr.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.random() * (i + 1) | 0; [a[i], a[j]] = [a[j], a[i]]; } return a.slice(0, n); };

  let stage = 0, items = [], dots = [], sorted = new Set(), selected = null, loaded = new Set(), sweep = null, mudImg, grimeImg, emptyImg;
  let t0 = 0, clockT = 0;
  const haulIdx = () => items.map((k, i) => ITEMS[k].bin === "haul" ? i : -1).filter(i => i >= 0);
  const setProgress = p => { fx.dataset.progress = Math.round(p); };

  const setStage = i => {
    stage = i; fx.dataset.stage = i; fx.dataset.progress = 0;
    panes.forEach((p, k) => p.classList.toggle("on", k === i));
    lis.forEach((li, k) => li.className = k < i ? "done" : k === i ? "now" : "");
    done.hidden = i < 3; skip.hidden = i >= 3;
    if (i === 1) startLoad();
    if (i === 2) startSweep();
    if (i === 3) {
      clearInterval(clockT); setProgress(100);
      if (!reduce) done.animate([{ opacity: 0, transform: "translateY(20px)" }, { opacity: 1, transform: "none" }], { duration: 600, easing: "ease-out" });
      done.querySelector(".btn").focus({ preventScroll: true });
    }
  };

  /* ---- step 1: sort ---- */
  const drawSort = () => {
    dotsEl.innerHTML = ""; listEl.innerHTML = ""; dots = [];
    items.forEach((k, i) => {
      const it = ITEMS[k], b = document.createElement("button");
      b.type = "button"; b.className = "dot"; b.textContent = i + 1;
      b.style.left = it.x + "%"; b.style.top = it.y + "%";
      b.setAttribute("aria-label", `Item ${i + 1}: ${it.name}`);
      b.addEventListener("click", () => select(i));
      dotsEl.append(b); dots.push(b);
      const li = document.createElement("li"); li.innerHTML = `<span>${it.name}</span><small></small>`; listEl.append(li);
    });
  };
  const select = i => {
    if (stage !== 0 || sorted.has(i)) return;
    selected = i; dots.forEach((d, k) => d.classList.toggle("on", k === i));
    selname.textContent = ITEMS[items[i]].name; tray.hidden = false;
    hint.textContent = `Item ${i + 1} selected. Choose a bin.`;
    if (!matchMedia("(hover:none)").matches) tray.querySelector("button").focus({ preventScroll: true });
  };
  const sortTo = bin => {
    if (selected === null) return;
    const i = selected, it = ITEMS[items[i]];
    if (bin === it.bin) {
      sorted.add(i); dots[i].classList.remove("on"); dots[i].classList.add("ok"); dots[i].textContent = "✓";
      dots[i].setAttribute("aria-label", `Item ${i + 1}: ${it.name}, ${BIN[bin]}`);
      listEl.children[i].classList.add("ok"); listEl.children[i].querySelector("small").textContent = BIN[bin];
      hint.textContent = `${BIN[bin]}. ${it.why}`;
      selected = null; tray.hidden = true; setProgress(sorted.size / items.length * 100);
      if (sorted.size === items.length) { setTimeout(() => stage === 0 && setStage(1), 1100); }
    } else {
      dots[i].classList.remove("shake"); void dots[i].offsetWidth; dots[i].classList.add("shake");
      hint.textContent = `Not ${BIN[bin].toLowerCase()}. ${it.why}`;
    }
  };
  tray.querySelectorAll("[data-bin]").forEach(b => b.addEventListener("click", () => sortTo(b.dataset.bin)));

  /* ---- step 2: load the haul items ---- */
  const fmt = ms => { const s = Math.floor(ms / 1000); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); };
  const drawLoad = () => {
    bedEl.innerHTML = '<span class="empty">Nothing on the truck yet</span>'; loadEl.innerHTML = ""; loaded = new Set();
    haulIdx().forEach(i => {
      const b = document.createElement("button"); b.type = "button"; b.className = "chip";
      b.textContent = ITEMS[items[i]].name; b.dataset.i = i;
      b.addEventListener("click", () => loadItem(i, b));
      loadEl.append(b);
    });
    ld.textContent = 0; meter.style.transform = "scaleX(0)"; clock.textContent = "0:00";
  };
  const startLoad = () => {
    drawLoad(); t0 = Date.now(); clearInterval(clockT); clockT = setInterval(() => clock.textContent = fmt(Date.now() - t0), 250);
    const first = loadEl.querySelector("button"); if (first && !matchMedia("(hover:none)").matches) first.focus({ preventScroll: true });
  };
  const loadItem = (i, b) => {
    if (stage !== 1 || loaded.has(i)) return;
    loaded.add(i); b.disabled = true;
    const span = document.createElement("span"); span.className = "piece"; span.textContent = ITEMS[items[i]].name;
    const empty = bedEl.querySelector(".empty"); if (empty) empty.remove(); bedEl.append(span);
    const ids = haulIdx(), p = loaded.size / ids.length * 100;
    ld.textContent = Math.round(p); meter.style.transform = `scaleX(${p / 100})`; setProgress(p);
    if (loaded.size === ids.length) { clearInterval(clockT); clock.textContent = fmt(Date.now() - t0); setTimeout(() => stage === 1 && setStage(2), 900); }
  };

  /* ---- step 3: sweep the floor (real shed photo, real grit texture) ---- */
  const startSweep = () => {
    if (sweep) return; sweep = true;
    imgs.then(() => ServiceGame({ root: document.getElementById("service-game"), label: "Empty garage floor: drag across it to sweep up the grit", W: 800, H: 533, reduce,
      drawBase: photoBase(emptyImg), drawMask: polygonMask(FLOOR),
      stages: [{ name: "Sweep the floor", icon: "•", hint: "Drag across the floor to sweep up the grit and dust.", mode: "erase", radius: 36, goal: .85, strength: .45,
        fill: grimeFill([grimeImg], mudImg) }],
      doneText: "Floor swept. The garage is empty.",
      onDone: () => setTimeout(() => stage === 2 && setStage(3), 700) }))
      .then(() => { const st = fx.querySelector(".sg-stage"); new MutationObserver(() => fx.dataset.progress = st.dataset.progress || 0).observe(st, { attributes: true }); })
      .catch(e => { console.error(e); document.getElementById("service-game").innerHTML = '<p>The sweep step could not load. Use "Skip to the result" below.</p>'; });
  };

  const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
  const imgs = Promise.all(["img/junk-empty-garage.jpg", "img/mud.webp", "img/grime-1.webp"].map(load))
    .then(([e, mu, g]) => { emptyImg = e; mudImg = mu; grimeImg = g; });

  /* a new random garage each play: two haul items always, three to donate or recycle, in a random order */
  const reset = () => {
    items = pick(["tote", "frame", "wicker", "mesh", "wire", "cardboard"], 3).concat(["chair", "duffel"]);
    items = pick(items, items.length);
    sorted = new Set(); selected = null; tray.hidden = true; sweep = null;
    document.getElementById("service-game").innerHTML = "";
    drawSort(); drawLoad(); setStage(0); setProgress(0);
    hint.textContent = "Tap a numbered item, then choose where it goes.";
  };
  skip.addEventListener("click", () => { clearInterval(clockT); setStage(3); });
  document.getElementById("gm-again").addEventListener("click", reset);
  reset();
})();
