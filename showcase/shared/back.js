/* Showcase-only: a slim bar along the bottom with a way back to the page they came from.
   The page gets matching bottom padding, so the bar never sits on top of the site's own content. */
(function () {
  if (document.getElementById("gs-back")) return;
  var from = new URLSearchParams(location.search).get("from");
  try { if (from) sessionStorage.setItem("gsFrom", from); else from = sessionStorage.getItem("gsFrom"); } catch (e) {}
  var home = from === "home";
  var bar = document.createElement("div");
  bar.id = "gs-back";
  var a = document.createElement("a");
  a.href = home ? "../../index.html" : "../../work.html";
  a.textContent = home ? "Back to home" : "Back to all our sites";
  a.setAttribute("aria-label", "Leave this demo and go back to " + (home ? "the Gulfside Studio home page" : "all our sites"));
  var note = document.createElement("span");
  note.textContent = "Sample site by Gulfside Studio";
  bar.appendChild(a); bar.appendChild(note);
  var H = 44;
  var s = document.createElement("style");
  s.textContent =
    "#gs-back{position:fixed;left:0;right:0;bottom:0;z-index:2147483000;height:" + H + "px;display:flex;align-items:center;justify-content:space-between;gap:12px;" +
    "padding:0 16px;font:600 14px/1 system-ui,-apple-system,'Segoe UI',sans-serif;background:#0F2233;color:#DCE8F4;border-top:1px solid #23394F}" +
    "#gs-back a{display:inline-flex;align-items:center;gap:8px;height:32px;padding:0 12px 0 10px;border-radius:8px;color:#fff;background:#2B7BD3;text-decoration:none}" +
    "#gs-back a::before{content:'';width:8px;height:8px;border-left:2px solid #fff;border-bottom:2px solid #fff;transform:rotate(45deg);margin-left:3px}" +
    "#gs-back a:hover{background:#1C5FA8}#gs-back a:focus-visible{outline:3px solid #9FD0F5;outline-offset:2px}" +
    "#gs-back span{font-weight:500;color:#93A8BC;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
    "@media (max-width:420px){#gs-back span{display:none}}" +
    "@media print{#gs-back{display:none}}";
  document.head.appendChild(s);
  document.body.appendChild(bar);
  /* Leave room for the bar, and sit above any bar the site pins to the bottom (sticky call bars on phones). */
  function fit() {
    var h = 0, all = document.body.getElementsByTagName("*");
    for (var i = 0; i < all.length; i++) {
      var el = all[i]; if (el === bar || bar.contains(el)) continue;
      var cs = getComputedStyle(el);
      if (cs.position === "fixed" && cs.display !== "none" && cs.visibility !== "hidden") {
        var r = el.getBoundingClientRect();
        if (r.height > 0 && r.height < innerHeight / 3 && r.bottom >= innerHeight - H - 2 && r.top > innerHeight / 2) h = Math.max(h, innerHeight - r.top - (parseFloat(bar.style.bottom) || 0));
      }
    }
    bar.style.bottom = h + "px";
    document.body.style.paddingBottom = (H + h) + "px";
  }
  fit(); addEventListener("resize", fit); addEventListener("load", fit); setTimeout(fit, 800);
})();
