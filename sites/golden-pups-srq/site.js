/* ===== Per-business config: the only block to edit for this shop ===== */
const BIZ = {
  name: "Golden Pups Dog Grooming",
  short: "Golden Pups",
  area: "Sarasota, FL",
  street: "5250 17th St, Unit 110, Sarasota, FL 34235",
  phone: "(941) 487-8541",
  phoneE164: "+19414878541",
  // Open days and hours, Eastern time. Monday and Sunday closed.
  hoursText: "Tuesday, Wednesday, Friday and Saturday 7:30 AM to 4 PM. Thursday 7:30 AM to 3:30 PM. Closed Monday and Sunday.",
  demoNote: "Demo site made for Golden Pups Dog Grooming from its public Google profile. Not live until the owner approves. The dog photos are stock images, not this shop's clients. See img/CREDITS.md."
};

/* open hours by weekday (0 = Sunday), decimal hours, Eastern time */
const OPEN = { 0: null, 1: null, 2: [7.5, 16], 3: [7.5, 16], 4: [7.5, 15.5], 5: [7.5, 16], 6: [7.5, 16] };
const DAY = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

function clock(h) {
  const hr = Math.floor(h), m = Math.round((h - hr) * 60), ap = hr < 12 ? "AM" : "PM";
  const h12 = hr % 12 === 0 ? 12 : hr % 12;
  return m ? `${h12}:${String(m).padStart(2, "0")} ${ap}` : `${h12} ${ap}`;
}

function openLine() {
  const now = new Date();
  const parts = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", weekday: "short", hour: "numeric", minute: "numeric", hourCycle: "h23" }).formatToParts(now);
  const get = t => parts.find(p => p.type === t).value;
  const wd = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].indexOf(get("weekday"));
  const t = Number(get("hour")) + Number(get("minute")) / 60;
  const today = OPEN[wd];
  if (today && t >= today[0] && t < today[1]) return { open: true, text: `Open now. Closes at ${clock(today[1])} today.` };
  if (today && t < today[0]) return { open: false, text: `Opens today at ${clock(today[0])}.` };
  for (let k = 1; k <= 7; k++) {
    const d = (wd + k) % 7, o = OPEN[d];
    if (o) return { open: false, text: `Opens ${k === 1 ? "tomorrow" : DAY[d]} at ${clock(o[0])}.` };
  }
  return { open: false, text: "Call for hours." };
}

{
  const page = document.body.dataset.page;
  const tel = "tel:" + BIZ.phoneE164;

  document.querySelectorAll("[data-biz]").forEach(e => e.textContent = BIZ[e.dataset.biz]);
  document.querySelectorAll("[data-biz-tel]").forEach(e => e.textContent = BIZ.phone);
  document.querySelectorAll("[data-tel]").forEach(e => e.setAttribute("href", tel));
  document.querySelectorAll("[data-page-link='" + page + "']").forEach(e => e.setAttribute("aria-current", "page"));
  document.querySelectorAll("[data-open]").forEach(e => { const s = openLine(); e.textContent = s.text; e.dataset.state = s.open ? "open" : "closed"; });
  document.querySelectorAll("[data-title]").forEach(e => { document.title = e.dataset.title + " | " + BIZ.name; });

  /* top bar: menu toggle on phones and reading progress on the bottom edge */
  const top = document.getElementById("top"), menu = top && top.querySelector(".menu");
  if (menu) menu.addEventListener("click", () => { const o = top.classList.toggle("open"); menu.setAttribute("aria-expanded", o); });
  const prog = top && top.querySelector(".read");
  if (prog) {
    let tick = false;
    const onScroll = () => { tick = false; const max = document.documentElement.scrollHeight - innerHeight;
      prog.style.transform = `scaleX(${max > 0 ? Math.min(1, scrollY / max) : 0})`; };
    addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });
    onScroll();
  }

  /* blocks fade in once they reach the screen (CSS hides them only when JS runs) */
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -6% 0px" });
  document.querySelectorAll(".lift").forEach(el => io.observe(el));

  /* book page: a demo form. It checks the fields and never sends anything. */
  const form = document.getElementById("bookform");
  if (form) {
    const q = new URLSearchParams(location.search).get("service");
    const svc = form.querySelector("#f-service");
    if (q && [...svc.options].some(o => o.value === q)) svc.value = q;

    const showErr = (id, msg) => { const f = document.getElementById(id); const err = f.querySelector(".msg"); err.textContent = msg; f.classList.toggle("bad", !!msg); f.querySelector("input,select,textarea").setAttribute("aria-invalid", !!msg); return !!msg; };
    const check = () => {
      const v = n => String(new FormData(form).get(n) || "").trim();
      let bad = false, first = null;
      const rules = [
        ["fg-name", () => !v("name") ? "Add your first name so we know who to call." : ""],
        ["fg-phone", () => !v("phone") ? "Add a phone number so we can call you back." : v("phone").replace(/\D/g, "").length !== 10 ? "Use 10 digits, area code first." : ""],
        ["fg-dog", () => !v("dog") ? "Add your dog's name." : ""],
        ["fg-day", () => !v("day") ? "Pick a day." : (["Monday", "Sunday"].includes(v("day")) ? "We are closed Mondays and Sundays. Pick Tuesday to Saturday." : "")],
        ["fg-service", () => !v("service") ? "Pick a service, or choose Not sure yet." : ""]
      ];
      rules.forEach(([id, fn]) => { const m = fn(); if (showErr(id, m)) { bad = true; first = first || document.getElementById(id).querySelector("input,select,textarea"); } });
      if (first) first.focus();
      return !bad;
    };
    form.addEventListener("submit", e => {
      e.preventDefault();
      if (!check()) return;
      const f = new FormData(form);
      const ok = document.getElementById("booked");
      ok.querySelector("[data-o=name]").textContent = String(f.get("name")).trim();
      ok.querySelector("[data-o=dog]").textContent = String(f.get("dog")).trim();
      ok.querySelector("[data-o=when]").textContent = `${f.get("day")}. Time: ${f.get("time")}`;
      form.hidden = true; ok.hidden = false; ok.scrollIntoView({ block: "center" });
    });
    form.querySelectorAll("input,select,textarea").forEach(el => el.addEventListener("change", () => { if (el.closest(".fg").classList.contains("bad")) check(); }));
  }
}
