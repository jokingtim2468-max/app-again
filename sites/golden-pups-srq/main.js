/* Motion: smooth scroll (Lenis) and the pinned bath-to-dry sequence (GSAP ScrollTrigger).
   Reduced motion and narrow screens get the still version: the four stages stacked, no pin, no smooth scroll. */
(() => {
  const root = document.documentElement;
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const wide = matchMedia("(min-width: 760px)").matches;
  if (typeof gsap === "undefined" || typeof ScrollTrigger === "undefined") return; /* the page still reads without JS motion */
  gsap.registerPlugin(ScrollTrigger);

  if (!still && typeof Lenis !== "undefined") {
    const lenis = new Lenis({ duration: 1.05, smoothWheel: true });
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000));
    gsap.ticker.lagSmoothing(0);
  }

  const run = document.querySelector(".tub-run");
  if (!run) return;
  const frames = [...run.querySelectorAll(".tub-frame")];
  const stages = [...run.querySelectorAll(".tub-stage")];
  const label = run.querySelector(".tub-now");

  const setStage = i => {
    frames.forEach((f, k) => f.classList.toggle("on", k === i));
    stages.forEach((s, k) => s.classList.toggle("on", k === i));
    run.dataset.stage = frames[i].dataset.name;
    if (label) label.textContent = stages[i].dataset.now;
  };

  if (still || !wide) { run.classList.add("still"); return; }

  run.classList.add("pinned");
  setStage(0);
  ScrollTrigger.create({
    trigger: run,
    start: "top top",
    end: () => "+=" + (innerHeight * 2.6),
    pin: run.querySelector(".tub-stick"),
    scrub: 0.4,
    onUpdate: self => setStage(Math.min(frames.length - 1, Math.floor(self.progress * frames.length)))
  });
  addEventListener("load", () => ScrollTrigger.refresh());
})();
