/* Home page motion: the truck bed fills as you scroll. GSAP + ScrollTrigger + Lenis come from vendor/. */
(() => {
  const bed = document.getElementById("bed");
  if (!bed || !window.gsap || !window.ScrollTrigger) return;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  gsap.registerPlugin(ScrollTrigger);

  const pieces = [...bed.querySelectorAll(".pc")];
  const size = bed.querySelector("[data-size]"), txt = bed.querySelector("[data-txt]");
  /* readout text for the fill, in the business's own words; prices are quoted by phone */
  const READ = [
    [.4, "1/4", "a few boxes and a chair so far"],
    [.7, "1/2", "about half a truck"],
    [.97, "3/4", "nearly full"],
    [2, "Full", "a full truck"]
  ];
  const setFill = f => {
    f = Math.max(0, Math.min(1, f));
    bed.style.setProperty("--f", f.toFixed(3));
    pieces.forEach(p => p.classList.toggle("on", f >= +p.dataset.at));
    const r = READ.find(([t]) => f < t);
    size.textContent = r[1]; txt.textContent = r[2];
    bed.setAttribute("aria-valuetext", r[1] + " of a truck, " + r[2]);
  };

  /* reduced motion: the whole bed is shown at once, no pinning, no smooth scroll */
  if (reduce) { setFill(1); return; }

  const lenis = new Lenis({ lerp: .1 });
  lenis.on("scroll", ScrollTrigger.update);
  gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);

  setFill(.34);
  const load = document.querySelector(".load");
  ScrollTrigger.matchMedia({
    /* laptops and desktops: the hero pins while the bed fills */
    "(min-width: 1001px)": () => {
      ScrollTrigger.create({ trigger: load, start: "top top", end: () => "+=" + Math.round(innerHeight * 1.4), pin: true, scrub: true, invalidateOnRefresh: true,
        onUpdate: s => setFill(.34 + .66 * s.progress) });
    },
    /* phones and tablets: no pin (the copy is taller than the screen); the bed fills as its section scrolls past */
    "(max-width: 1000px)": () => {
      ScrollTrigger.create({ trigger: bed, start: "top 85%", end: "center 45%", scrub: true,
        onUpdate: s => setFill(.34 + .66 * s.progress) });
    }
  });
  addEventListener("load", () => ScrollTrigger.refresh());
})();
