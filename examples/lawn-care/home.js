/* Home page: the month dial (signature moment), headline split, smooth scroll (GSAP + Lenis, vendor/). */
(() => {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  gsap.registerPlugin(ScrollTrigger);
  if (!reduce) {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
  }

  /* headline: words rise into place once */
  document.querySelectorAll("[data-split]").forEach(el => {
    const txt = el.textContent.trim(); el.setAttribute("aria-label", txt);
    el.innerHTML = txt.split(/\s+/).map(w => `<span class="w" aria-hidden="true"><span>${w}</span></span>`).join(" ");
    if (!reduce) gsap.from(el.querySelectorAll(".w>span"), { yPercent: 110, duration: 1, ease: "expo.out", stagger: .06, delay: .1 });
  });

  /* ===== the month dial: it turns to the current month ===== */
  const MONTHS = [
    { m: "Jan", full: "January", season: "Winter", due: ["Mow less often as growth slows, and keep the blades sharp.", "Pull the winter weeds, dandelion and clover, while the soil is soft."], watch: "Brown patches from a cold snap. Wait for spring growth before you re-sod." },
    { m: "Feb", full: "February", season: "Winter", due: ["Pre-emergent for crabgrass goes down before the soil warms. Timing is set by your county extension office.", "Edge the walks and beds once the ground firms up."], watch: "Winter weeds going to seed along the drive." },
    { m: "Mar", full: "March", season: "Spring", due: ["The grass wakes up: first full mow at its height for the grass type.", "Fertilizer where your county allows it, and a soil check if it has been years."], watch: "Last summer's chinch bug patches in the sun." },
    { m: "Apr", full: "April", season: "Spring", due: ["Weekly mowing starts. Cut no more than a third of the blade at a time.", "Spot-pull weeds before they set seed."], watch: "Sedges and dollar weed in the wet low spots." },
    { m: "May", full: "May", season: "Spring", due: ["Last feeding window before the rainy-season blackout in many Florida counties. Check your county's dates.", "Look for chinch bugs along the hot edges of the lawn."], watch: "Thin, yellowing turf in full sun." },
    { m: "Jun", full: "June", season: "Summer", due: ["Fertilizer blackout starts June 1 in many counties, so no nitrogen or phosphorus until it lifts.", "Mow at the top of the height range. Keep the blades sharp."], watch: "Chinch bugs and grubs in the heat." },
    { m: "Jul", full: "July", season: "Summer", due: ["Mow high and water early, only when the lawn needs it.", "Blow the walks and drive clear after every storm."], watch: "Drought stress in full sun and along the drive." },
    { m: "Aug", full: "August", season: "Summer", due: ["Grub and chinch bug check on the sunny side of the house.", "Overgrown patches get one cut-back, then back on the weekly plan."], watch: "Fungus in wet, shady spots." },
    { m: "Sep", full: "September", season: "Fall", due: ["Blackout is still on in many counties until September 30. Check before you feed.", "Clear storm debris from the lawn and the beds."], watch: "Storm damage after big rain." },
    { m: "Oct", full: "October", season: "Fall", due: ["Feeding window reopens in many counties. Check the rules before the first pass.", "Start winter weed control on the lawn."], watch: "Winter weeds coming up in the thin spots." },
    { m: "Nov", full: "November", season: "Fall", due: ["Last high-growth mows. Lower the deck a notch only if the grass still grows.", "Spot-treat winter weeds where they show."], watch: "Frost-dulled blades on the north side." },
    { m: "Dec", full: "December", season: "Winter", due: ["Mow less often. Keep the blades sharp for the next spring.", "Clear leaves and yard debris off the grass so it does not smother."], watch: "Shade areas thinning out over winter." }
  ];
  document.querySelectorAll(".plan-table tr[data-m]").forEach(tr => { if (tr.dataset.m.split(",").map(Number).includes(new Date().getMonth())) tr.classList.add("now-season"); });
  const dial = document.getElementById("dial");
  const R = [], state = { v: 0 }; let rot = 0, cur = 0, moved = false;
  const wrap = a => ((a % 360) + 540) % 360 - 180;           // shortest turn, -180..180
  const at = r => ((Math.round(-r / 30) % 12) + 12) % 12;      // which month sits under the pointer
  const setRot = v => { rot = v; dial.style.setProperty("--rot", v + "deg"); };
  const ring = document.createElement("div"); ring.className = "dial-ring"; ring.setAttribute("role", "group");
  ring.setAttribute("aria-label", "Month dial. Drag it, tap a month, or use the arrow keys.");
  MONTHS.forEach((mo, i) => { const w = document.createElement("i"); w.className = "wedge"; w.setAttribute("aria-hidden", "true"); w.style.setProperty("--i", i); ring.append(w); });
  const moBtns = MONTHS.map((mo, i) => {
    const b = document.createElement("button"); b.type = "button"; b.className = "mo"; b.style.setProperty("--i", i);
    b.setAttribute("aria-label", mo.full); b.setAttribute("aria-pressed", "false"); b.innerHTML = `<span>${mo.m}</span>`;
    b.addEventListener("click", () => { if (!moved) select(i); });
    b.addEventListener("keydown", e => key(e, i));
    ring.append(b); return b;
  });
  const wedges = [...ring.querySelectorAll(".wedge")];
  dial.append(ring);
  dial.insertAdjacentHTML("beforeend", `<div class="dial-rim" aria-hidden="true"></div><div class="dial-hub" aria-live="off"><b></b><span></span></div><i class="dial-pointer" aria-hidden="true"></i>`);
  const hubM = dial.querySelector(".dial-hub b"), hubS = dial.querySelector(".dial-hub span");
  const dueBox = document.getElementById("due"), nowLine = document.getElementById("today");

  function show(i) {
    cur = i; const mo = MONTHS[i];
    wedges.forEach((w, k) => w.classList.toggle("on", k === i));
    moBtns.forEach((b, k) => { b.classList.toggle("on", k === i); b.setAttribute("aria-pressed", k === i); });
    hubM.textContent = mo.full; hubS.textContent = mo.season;
    if (dueBox) dueBox.innerHTML = `<h3>What is due in ${mo.full}</h3><ol>${mo.due.map(d => `<li>${d}</li>`).join("")}</ol><p class="watch"><b>Watch for:</b> ${mo.watch}</p>`;
  }
  function select(i, quick) {
    const target = rot + wrap(-i * 30 - rot);
    show(i);
    if (reduce || quick) return setRot(target);
    gsap.to(state, { v: target, duration: 1.1, ease: "power3.inOut", onStart: () => { state.v = rot; }, onUpdate: () => setRot(state.v) });
  }
  function key(e, i) {
    const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (!d) return; e.preventDefault(); const n = (i + d + 12) % 12; select(n); moBtns[n].focus();
  }

  /* drag the ring to turn it, then it snaps to the nearest month */
  let drag = null;
  const angleOf = e => { const r = dial.getBoundingClientRect(), dx = e.clientX - (r.left + r.width / 2), dy = e.clientY - (r.top + r.height / 2); return Math.atan2(dx, -dy) * 180 / Math.PI; };
  ring.addEventListener("pointerdown", e => {   // capture only once a real drag starts, so plain taps still click the months
    drag = { a: angleOf(e), x: e.clientX, y: e.clientY, id: e.pointerId }; moved = false; gsap.killTweensOf(state); });
  ring.addEventListener("pointermove", e => { if (!drag) return;
    if (!moved && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) > 6) { moved = true; ring.setPointerCapture(drag.id); }
    if (!moved) return; const a = angleOf(e); setRot(rot + wrap(a - drag.a)); drag.a = a; });
  const end = () => { if (!drag) return; const was = moved; drag = null; if (was) { select(at(rot)); } setTimeout(() => { moved = false; }, 0); };
  ring.addEventListener("pointerup", end); ring.addEventListener("pointercancel", end);
  /* the month wheel starts in January and turns to the current month */
  const now = new Date().getMonth();
  if (nowLine) nowLine.textContent = `It is ${MONTHS[now].full} in ${BIZ.city}. Here is what the lawn needs this month.`;
  setRot(0); show(0);
  document.getElementById("due-prev")?.addEventListener("click", () => select((cur + 11) % 12));
  document.getElementById("due-next")?.addEventListener("click", () => select((cur + 1) % 12));
  setTimeout(() => select(now), reduce ? 0 : 350);

  addEventListener("load", () => ScrollTrigger.refresh());
})();
