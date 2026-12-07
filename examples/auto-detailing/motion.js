/* Motion for every page: Lenis smooth scroll and GSAP reveals (vendor/), the hero spotlight, and the wash game
   (ServiceGame, detailerStages and the photo helpers live in service-game.js). Nothing here is needed to read the page. */
(() => {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const clamp = v => Math.max(0, Math.min(100, v));

  /* ----- smooth scroll and reveals (skipped for reduced motion) ----- */
  if (window.gsap && window.ScrollTrigger) {
    gsap.registerPlugin(ScrollTrigger);
    if (!reduce) {
      document.documentElement.classList.add("gsap");
      if (window.Lenis) {
        const lenis = new Lenis({ lerp: .12 });
        lenis.on("scroll", ScrollTrigger.update);
        gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0);
      }
      ScrollTrigger.batch("[data-reveal]", { start: "top 90%", once: true,
        onEnter: els => gsap.to(els, { opacity: 1, y: 0, duration: .9, ease: "power3.out", stagger: .08, overwrite: true }) });
      addEventListener("load", () => ScrollTrigger.refresh());
    }
  }

  /* ----- hero spotlight: the light follows the mouse, a finger or the arrow keys ----- */
  const spot = document.querySelector(".spot");
  if (spot) {
    let tx = 67, ty = 56, cx = 67, cy = 56, raf = 0;
    const paint = () => { spot.style.setProperty("--x", cx.toFixed(2) + "%"); spot.style.setProperty("--y", cy.toFixed(2) + "%"); };
    const frame = () => { cx += (tx - cx) * .2; cy += (ty - cy) * .2; paint();
      raf = Math.abs(tx - cx) + Math.abs(ty - cy) > .05 ? requestAnimationFrame(frame) : 0; };
    const aim = (x, y) => { tx = clamp(x); ty = clamp(y);
      if (reduce) { cx = tx; cy = ty; paint(); } else if (!raf) raf = requestAnimationFrame(frame); };
    const at = e => { const r = spot.getBoundingClientRect(); return [(e.clientX - r.left) / r.width * 100, (e.clientY - r.top) / r.height * 100]; };
    spot.addEventListener("pointermove", e => aim(...at(e)));
    spot.addEventListener("pointerdown", e => aim(...at(e)));
    spot.addEventListener("keydown", e => {
      const d = { ArrowLeft: [-4, 0], ArrowRight: [4, 0], ArrowUp: [0, -4], ArrowDown: [0, 4] }[e.key];
      if (!d) return; e.preventDefault(); aim(tx + d[0], ty + d[1]); });
    paint();
    /* on arrival the light sweeps from the left edge onto the car (motion only; reduced motion starts lit) */
    if (!reduce) { cx = 30; paint(); setTimeout(() => aim(67, 56), 500); }
  }

  /* ----- the wash: pre-rinse, snow foam, rinse off, polish. Starts when the bay nears the screen ----- */
  const mount = document.getElementById("wash");
  if (mount && window.ServiceGame) {
    const cta = document.querySelector(".sg-cta");
    const load = src => { const i = new Image(); i.src = src; return i.decode().then(() => i); };
    let started = false;
    const start = () => {
      if (started) return; started = true;
      Promise.all(["img/car.jpg", "img/car-mask.png", "img/foam-detail.webp", "img/mud.webp"].map(load)).then(([car, mask, foam, mud]) => {
        ServiceGame({ root: mount, label: "Orange sedan, front view: pre-rinse, cover in snow foam, rinse, then polish by dragging across the car",
          W: 800, H: 600, reduce,
          drawBase: photoBase(car), drawMask: imageMask(mask),
          stages: detailerStages([foam], mud, null),
          doneText: "Showroom shine. That is what a full detail looks like on your car.",
          onDone: () => { mount.querySelector('.sg-stage').dataset.progress = 100; cta.hidden = false; if (!reduce && window.gsap) gsap.from(cta, { opacity: 0, y: 14, duration: .6, ease: "power3.out" }); } });
        /* the CTA only shows at the finish; it hides again when the player starts over */
        const st = mount.querySelector(".sg-stage");
        new MutationObserver(() => { if (+st.dataset.stage === 0) cta.hidden = true; }).observe(st, { attributes: true, attributeFilter: ["data-stage"] });
      }).catch(e => { console.error(e); mount.innerHTML = '<p>The game could not load. Please refresh the page.</p>'; });
    };
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); start(); } }, { rootMargin: "200px 0px" });
      io.observe(mount);
    } else start();
  }
})();
