/* Hero board: a clock runs from 10:00 AM checkout to 4:00 PM check-in, and each job ticks when its time comes.
   Scroll moves a playhead along the day ruler. Reduced motion shows the finished board at once. */
(() => {
  const board = document.querySelector("[data-board]");
  if (!board) return;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const clock = board.querySelector("[data-clock]"), meter = board.querySelector("[data-meter]");
  const ready = board.querySelector("[data-ready]"), again = board.querySelector("[data-again]");
  const rows = [...board.querySelectorAll("[data-task]")].map(el => ({ el, at: +el.dataset.at, state: el.querySelector(".state") }));
  const END = 360;          /* minutes from 10:00 AM to 4:00 PM */
  const RUN = 12000;        /* the whole day takes 12 seconds on screen */
  let t0 = null, raf = 0;

  const fmt = m => {
    const t = 600 + Math.round(m), h24 = Math.floor(t / 60), mi = t % 60;
    const h = h24 % 12 === 0 ? 12 : h24 % 12;
    return h + ":" + String(mi).padStart(2, "0") + " " + (h24 >= 12 ? "PM" : "AM");
  };

  /* state for minute m: done, the first open job is "doing", the rest wait */
  function show(m) {
    let doing = false;
    rows.forEach(r => {
      let s;
      if (m >= r.at) s = "done";
      else if (!doing) { s = "doing"; doing = true; }
      else s = "wait";
      if (r.el.dataset.state !== s) {
        r.el.dataset.state = s;
        r.state.textContent = s === "done" ? "Done" : s === "doing" ? "In progress" : "Waiting";
      }
    });
    clock.textContent = fmt(Math.min(m, END));
    meter.style.transform = "scaleX(" + Math.min(1, m / END) + ")";
    ready.hidden = m < END;
  }

  function frame(now) {
    if (t0 === null) t0 = now;
    const m = Math.min(END, (now - t0) / RUN * END);
    show(m);
    if (m < END) raf = requestAnimationFrame(frame);
    else raf = 0;
  }

  function run() {
    cancelAnimationFrame(raf);
    t0 = null;
    if (reduce) return show(END);
    show(0);
    raf = requestAnimationFrame(frame);
  }

  again.addEventListener("click", run);
  setTimeout(run, 500);

  /* the playhead follows scroll along the ruler (desktop only) */
  const ruler = document.querySelector("[data-ruler] .ruler"), head = document.querySelector("[data-head]");
  if (ruler && head && window.ScrollTrigger && window.gsap && !reduce) {
    const mq = matchMedia("(min-width: 760px)");
    const trig = ScrollTrigger.create({
      trigger: ruler, start: "top 80%", end: "bottom 45%", scrub: true,
      onUpdate: s => { if (mq.matches) head.style.transform = "translateX(" + (s.progress * ruler.offsetWidth) + "px)"; }
    });
    mq.addEventListener("change", () => { head.style.transform = ""; trig.refresh(); });
  }
})();
