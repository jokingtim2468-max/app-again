/* Per-client config: the only block the builder edits. */
const BIZ = {
  name: "La Ceiba Cafecito",
  city: "Tampa",
  area: "Ybor City, Tampa",
  phone: "(555) 555-0121",
  hours: "Call for today's hours",
  demoNote: "Sample site made by Gulfside Studio."
};

/* Shared behaviour: top bar, language toggle, the 3:05 clock. Works with JS off, because the HTML already holds the content. */
(() => {
  const tel = BIZ.phone.replace(/\D/g, "");
  document.querySelectorAll("[data-biz]").forEach(e => { if (BIZ[e.dataset.biz]) e.textContent = BIZ[e.dataset.biz]; });
  document.querySelectorAll("[data-tel]").forEach(e => e.href = "tel:" + tel);

  /* top bar: solid, with a red progress line along its bottom edge */
  const bar = document.querySelector(".topbar"), prog = bar.querySelector(".progress"), carta = bar.querySelector(".carta");
  let tick = false;
  const onScroll = () => { tick = false; const max = document.documentElement.scrollHeight - innerHeight;
    prog.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
  addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();
  carta.addEventListener("click", () => { const open = bar.classList.toggle("open"); carta.setAttribute("aria-expanded", open); });
  bar.querySelectorAll(".tabs a").forEach(a => a.addEventListener("click", () => { bar.classList.remove("open"); carta.setAttribute("aria-expanded", "false"); }));

  /* Spanish toggle: swaps the text of every [data-es] element; the English original is kept in data-en */
  let es = false;
  document.querySelectorAll("[data-es]").forEach(e => e.dataset.en = e.textContent);
  const lang = bar.querySelector("[data-lang]");
  const setLang = on => {
    es = on;
    document.documentElement.lang = on ? "es" : "en";
    document.querySelectorAll("[data-es]").forEach(e => e.textContent = on ? e.dataset.es : e.dataset.en);
    lang.textContent = on ? "English" : "Español";
    lang.setAttribute("aria-label", on ? "Switch to English" : "Cambiar a español");
    lang.setAttribute("aria-pressed", on);
    carta.textContent = on ? "La carta" : "Menu";
  };
  const remember = on => { try { sessionStorage.setItem("cuban-lang", on ? "es" : "en"); } catch (e) { /* private mode: keep it for this page only */ } };
  lang.addEventListener("click", () => { setLang(!es); remember(es); });
  let saved = null; try { saved = sessionStorage.getItem("cuban-lang"); } catch (e) { /* ignore */ }
  if (saved === "es") setLang(true);

  /* the 3:05 cafecito clock: analog face and countdown, both from the visitor's own clock */
  const face = document.querySelector(".clockface");
  if (face) {
    const ticks = face.querySelector("#ticks"), hh = face.querySelector("#hh"), mh = face.querySelector("#mh"), sh = face.querySelector("#sh");
    const NS = "http://www.w3.org/2000/svg";
    for (let i = 0; i < 12; i++) {
      const a = i * 30 * Math.PI / 180, r1 = i % 3 === 0 ? 44 : 48, r2 = 53;
      const l = document.createElementNS(NS, "line");
      l.setAttribute("class", "tick");
      l.setAttribute("x1", 60 + Math.sin(a) * r1); l.setAttribute("y1", 60 - Math.cos(a) * r1);
      l.setAttribute("x2", 60 + Math.sin(a) * r2); l.setAttribute("y2", 60 - Math.cos(a) * r2);
      ticks.appendChild(l);
    }
    const count = document.getElementById("count"), kicker = face.parentElement.querySelector(".kicker");
    const pad = n => String(n).padStart(2, "0");
    const draw = () => {
      const now = new Date(), h = now.getHours(), m = now.getMinutes(), s = now.getSeconds();
      hh.setAttribute("transform", `rotate(${((h % 12) + m / 60) * 30} 60 60)`);
      mh.setAttribute("transform", `rotate(${(m + s / 60) * 6} 60 60)`);
      sh.setAttribute("transform", `rotate(${s * 6} 60 60)`);
      const target = new Date(now); target.setHours(15, 5, 0, 0);
      const inBreak = now >= target && now < new Date(target.getTime() + 60000);
      if (!es) kicker.textContent = "Cafecito at 3:05 pm, by your clock";
      else kicker.textContent = "Cafecito a las 3:05 pm, según su reloj";
      if (inBreak) {
        count.textContent = es ? "Son las 3:05. Hora del cafecito." : "It is 3:05. Cafecito time.";
        return;
      }
      if (now >= target) target.setDate(target.getDate() + 1);
      const diff = target - now;
      const hrs = Math.floor(diff / 3600000), mins = Math.floor(diff % 3600000 / 60000), secs = Math.floor(diff % 60000 / 1000);
      count.textContent = es ? `Faltan ${hrs} h ${pad(mins)} min ${pad(secs)} s` : `${hrs} h ${pad(mins)} min ${pad(secs)} s to go`;
      count.setAttribute("datetime", `PT${hrs}H${mins}M${secs}S`);
    };
    draw();
    setInterval(draw, 1000);
    lang.addEventListener("click", draw);
  }
})();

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
