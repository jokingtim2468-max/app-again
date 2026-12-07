/* Hero deck: sample sites turn like pages, in a random order. The turned page and the next page peek out at the sides; hover either edge to flip.
   Pauses while the pointer or keyboard focus is on it, or the tab is hidden. Clicking the front card opens that site. */
(function () {
  var deck = document.querySelector(".deck"); if (!deck || typeof SITES === "undefined") return;
  var reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  var order = SITES.slice();
  for (var j = order.length - 1; j > 0; j--) { var r = Math.floor(Math.random() * (j + 1)), t = order[j]; order[j] = order[r]; order[r] = t; }
  deck.innerHTML = ""; deck.classList.add("live");
  var cards = order.map(function (s) {
    var a = document.createElement("a"); a.href = "work/" + s[0] + "/index.html?from=home";
    a.innerHTML = '<img src="img/work/' + s[0] + '.jpg" alt="' + s[2] + ' sample site, ' + s[3] + '" decoding="async" draggable="false"><span>' + s[2] + ", " + s[3] + "</span>";
    deck.appendChild(a); return a;
  });
  var n = cards.length, i = 0, paused = false;
  // Like a book: the page you just turned peeks out on the left, the next page peeks out on the right.
  function place() {
    cards.forEach(function (c, k) {
      var d = (k - i + n) % n;
      c.dataset.pos = d === 0 ? "0" : d === 1 ? "next" : d === n - 1 ? "prev" : d === 2 ? "wait" : "gone";
      c.tabIndex = d === 0 ? 0 : -1; c.setAttribute("aria-hidden", d === 0 ? "false" : "true");
      c.title = d === 1 ? "Next site" : d === n - 1 ? "Previous site" : "";
    });
  }
  function go(step) { i = (i + step + n) % n; place(); }
  // Hovering an edge turns the page. To turn again, move back onto the front page (or off the deck) and onto an edge,
  // so a page that slides in under the pointer does not keep turning by itself.
  var armed = true;
  deck.addEventListener("pointermove", function (e) {
    if (e.pointerType === "touch") return;
    var c = e.target.closest("a"); if (!c) return; var p = c.dataset.pos;
    if (p === "0") { armed = true; return; }
    if (armed && (p === "next" || p === "prev")) { armed = false; go(p === "next" ? 1 : -1); }
  });
  deck.addEventListener("mouseleave", function () { armed = true; });
  deck.addEventListener("click", function (e) {
    var c = e.target.closest("a"); if (!c) return; var p = c.dataset.pos;
    if (p === "next") { e.preventDefault(); go(1); } else if (p === "prev") { e.preventDefault(); go(-1); }
  });
  deck.tabIndex = 0; deck.setAttribute("role", "region"); deck.setAttribute("aria-roledescription", "carousel");
  deck.addEventListener("keydown", function (e) {
    if (e.key === "ArrowRight") { go(1); e.preventDefault(); } if (e.key === "ArrowLeft") { go(-1); e.preventDefault(); }
  });
  var x0 = null;
  deck.addEventListener("pointerdown", function (e) { x0 = e.clientX; });
  deck.addEventListener("pointerup", function (e) { if (x0 === null) return; var dx = e.clientX - x0; x0 = null; if (Math.abs(dx) > 40) go(dx < 0 ? 1 : -1); });
  ["mouseenter", "focusin"].forEach(function (ev) { deck.addEventListener(ev, function () { paused = true; }); });
  ["mouseleave", "focusout"].forEach(function (ev) { deck.addEventListener(ev, function () { paused = false; }); });
  if (reduce) deck.classList.add("still");
  else setInterval(function () { if (!paused && !document.hidden) go(1); }, 3200);
  place();
})();
