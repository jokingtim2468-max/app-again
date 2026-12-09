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
  name: "Gulfside Pool Co.",
  city: "Sarasota",
  area: "Sarasota, Siesta Key, Lakewood Ranch and Venice",
  phone: "(941) 555-0144",
  hours: "Mon to Sat, 7 am to 5 pm.",
  demoNote: "Example site for a fictional business. Photos: Unsplash."
};

/* ===== page code: fills the business details, the caustic light, the route line, the booking form ===== */
(() => {
  const TAU = Math.PI * 2;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const hasGsap = typeof gsap !== "undefined" && typeof ScrollTrigger !== "undefined";
  const tel = "+1" + BIZ.phone.replace(/\D/g, "");

  /* business details: the HTML already holds the same text, so the page reads without JS */
  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:" + tel);
  document.querySelectorAll("[data-call]").forEach(e => e.textContent = "Call " + BIZ.phone);
  document.title = document.title.replace("{biz}", BIZ.name);

  /* smooth scroll (Lenis) on the GSAP ticker, unless the visitor asked for less motion */
  if (hasGsap && !reduce && typeof Lenis !== "undefined") {
    const lenis = new Lenis({ lerp: .1 });
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000));
    gsap.ticker.lagSmoothing(0);
  }

  /* reveal on scroll; with reduced motion or no GSAP everything simply shows */
  const revealEls = document.querySelectorAll(".rv");
  if (hasGsap && !reduce) {
    ScrollTrigger.batch(".rv", { start: "top 88%", once: true,
      onEnter: els => gsap.to(els, { opacity: 1, y: 0, duration: .9, ease: "power3.out", stagger: .08, clearProps: "transform" }) });
  } else revealEls.forEach(e => e.classList.add("in"));

  /* the route line fills as you scroll down the timeline */
  const fill = document.querySelector(".run-fill");
  if (fill) {
    if (hasGsap && !reduce) gsap.to(fill, { scaleY: 1, ease: "none",
      scrollTrigger: { trigger: ".run", start: "top 72%", end: "bottom 62%", scrub: true } });
    else fill.style.transform = "none";
  }

  /* ===== caustic light: sunlight through moving water, drawn over the page ===== */
  /* the caustic tile is computed once from a small sum of moving waves; it is then slid with scroll, so the light
     ripples as you scroll. Reduced motion: drawn once, not moving. Pointer-free, so touch and keys are unaffected. */
  function causticTile(n, t0) {
    const c = document.createElement("canvas"); c.width = c.height = n;
    const g = c.getContext("2d"), im = g.createImageData(n, n), d = im.data;
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      const px = (x / n * TAU) % TAU - 250, py = (y / n * TAU) % TAU - 250;
      let ix = px, iy = py, s = 1;
      for (let k = 0; k < 5; k++) {
        const t = t0 * (1 - 3.5 / (k + 1));
        ix = px + Math.cos(t - ix) + Math.sin(t + iy);
        iy = py + Math.sin(t - iy) + Math.cos(t + ix);
        s += 1 / Math.hypot(px / (Math.sin(ix + t) / .005), py / (Math.cos(iy + t) / .005));
      }
      s = 1.17 - Math.pow(s / 5, 1.4);
      let v = Math.pow(Math.abs(s), 8);
      if (!Number.isFinite(v)) v = 0;
      v = Math.min(1, v);
      const o = (y * n + x) * 4;
      d[o] = 186; d[o + 1] = 244; d[o + 2] = 251; d[o + 3] = v * 255;
    }
    g.putImageData(im, 0, 0);
    return c;
  }
  {
    const light = document.createElement("canvas");
    light.className = "light"; light.setAttribute("aria-hidden", "true");
    document.body.appendChild(light);
    const cx = light.getContext("2d");
    const tileA = causticTile(256, .35), tileB = causticTile(192, 1.9);
    let pA = null, pB = null, raf = 0;
    const size = () => {
      light.width = innerWidth; light.height = innerHeight;
      pA = cx.createPattern(tileA, "repeat"); pB = cx.createPattern(tileB, "repeat");
    };
    const paint = now => {
      const y = scrollY, w = light.width, h = light.height, drift = reduce ? 0 : now * .004;
      cx.setTransform(1, 0, 0, 1, 0, 0); cx.clearRect(0, 0, w, h);
      pA.setTransform(new DOMMatrix().scale(.9).translate(-y * .22 - drift, -y * .4 + drift * .5));
      pB.setTransform(new DOMMatrix().scale(1.25).translate(y * .3 + drift * .6, -y * .18));
      cx.globalCompositeOperation = "source-over"; cx.fillStyle = pA; cx.fillRect(0, 0, w, h);
      cx.globalCompositeOperation = "lighter"; cx.globalAlpha = .5; cx.fillStyle = pB; cx.fillRect(0, 0, w, h);
      cx.globalAlpha = 1; cx.globalCompositeOperation = "source-over";
    };
    const loop = now => { paint(now); raf = requestAnimationFrame(loop); };
    size();
    addEventListener("resize", () => { size(); if (reduce) paint(0); });
    if (reduce) paint(0); else raf = requestAnimationFrame(loop);
  }

  /* ===== booking form: validated here; the demo never sends anything ===== */
  const form = document.querySelector("#bookform");
  if (form) {
    form.addEventListener("submit", e => {
      e.preventDefault();
      const f = new FormData(form), err = form.querySelector(".err");
      const check = () => { const f = new FormData(form), bad = {};
        [["name", "your name"], ["phone", "a phone number"], ["zip", "your ZIP code"]].forEach(([k, v]) => { if (!String(f.get(k) || "").trim()) bad[k] = "Please add " + v + " so the office can reach you."; });
        if (!bad.phone && String(f.get("phone")).replace(/\D/g, "").length < 10) bad.phone = "That phone number looks short. Use 10 digits, area code first.";
        return bad; };
      err.textContent = "";
      if (showFieldErrs(form, check)) return;
      const ok = document.querySelector(".ok");
      ok.querySelector("[data-o=name]").textContent = f.get("name").trim().split(" ")[0];
      ok.querySelector("[data-o=what]").textContent = String(f.get("issue")).toLowerCase();
      ok.querySelector("[data-o=when]").textContent = String(f.get("when")).toLowerCase();
      ok.classList.add("on"); form.hidden = true; ok.focus(); ok.scrollIntoView({ block: "center" });
    });
  }
})();
