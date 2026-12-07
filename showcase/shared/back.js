/* Showcase-only: a way back from a demo site to the page they came from. */
(function () {
  if (document.getElementById("gs-back")) return;
  var a = document.createElement("a");
  a.id = "gs-back";
  /* Go back to wherever they came from: the home page or the work board. Remembered across pages of the demo. */
  var from = new URLSearchParams(location.search).get("from");
  try { if (from) sessionStorage.setItem("gsFrom", from); else from = sessionStorage.getItem("gsFrom"); } catch (e) {}
  var home = from === "home";
  a.href = home ? "../../index.html" : "../../work.html";
  a.textContent = home ? "Back to home" : "Back to all our sites";
  a.setAttribute("aria-label", "Leave this demo and go back to " + (home ? "the Gulfside Studio home page" : "all our sites"));
  var s = document.createElement("style");
  s.textContent =
    "#gs-back{position:fixed;left:16px;bottom:16px;z-index:2147483000;display:inline-flex;align-items:center;gap:8px;" +
    "min-height:44px;padding:0 18px 0 14px;border-radius:10px;font:600 15px/1 system-ui,-apple-system,'Segoe UI',sans-serif;" +
    "color:#F4EBDD;background:#0A3440;border:1px solid rgba(244,235,221,.25);box-shadow:0 6px 20px rgba(10,52,64,.35);" +
    "text-decoration:none;transition:transform .18s cubic-bezier(.3,1.5,.6,1)}" +
    "#gs-back::before{content:'';width:9px;height:9px;border-left:2px solid #E8673C;border-bottom:2px solid #E8673C;transform:rotate(45deg);margin-left:4px}" +
    "#gs-back.tuck{transform:translateY(calc(100% + 24px));opacity:0;pointer-events:none}" +
    "#gs-back{transition:transform .25s ease,opacity .2s ease}" +
    "#gs-back:hover{transform:translateY(-2px)}#gs-back:active{transform:scale(.97)}" +
    "#gs-back:focus-visible{outline:3px solid #E8673C;outline-offset:3px}" +
    "@supports (backdrop-filter:blur(1px)){#gs-back{background:rgba(10,52,64,.82);backdrop-filter:blur(14px)}}" +
    "@media (prefers-reduced-motion:reduce){#gs-back{transition:none}}" +
    "@media print{#gs-back{display:none}}";
  document.head.appendChild(s);
  document.body.appendChild(a);
  /* Sit above any bar the site pins to the bottom (sticky call bars on phones). */
  function lift() {
    var h = 0, all = document.body.getElementsByTagName("*");
    for (var i = 0; i < all.length; i++) {
      var el = all[i]; if (el === a) continue;
      var cs = getComputedStyle(el);
      if ((cs.position === "fixed" || cs.position === "sticky") && cs.display !== "none" && cs.visibility !== "hidden") {
        var r = el.getBoundingClientRect();
        if (r.height > 0 && r.height < innerHeight / 3 && r.bottom >= innerHeight - 2 && r.top > innerHeight / 2) h = Math.max(h, innerHeight - r.top);
      }
    }
    a.style.bottom = (16 + h) + "px";
  }
  /* Tuck away while scrolling down so it never sits on top of what they are reading; back as soon as they scroll up or reach the end. */
  var y0 = scrollY;
  addEventListener("scroll", function () {
    var y = scrollY, end = y + innerHeight >= document.documentElement.scrollHeight - 4;
    a.classList.toggle("tuck", y > y0 + 4 && y > 120 && !end); if (Math.abs(y - y0) > 4) y0 = y;
  }, { passive: true });
  lift(); addEventListener("resize", lift); addEventListener("load", lift); setTimeout(lift, 800);
})();
