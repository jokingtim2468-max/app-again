/* Hero deck: flip through every sample site. Front card opens the site; others come to the front.
   Buttons, arrow keys, swipe/drag and the trackpad all work. One smooth transition, no bounce. */
(function () {
  var deck = document.querySelector(".deck"); if (!deck || typeof SITES === "undefined") return;
  var reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  deck.innerHTML = ""; deck.classList.add("live");
  var cards = SITES.map(function (s) {
    var a = document.createElement("a"); a.href = "work/" + s[0] + "/index.html";
    a.innerHTML = '<img src="img/work/' + s[0] + '.jpg" alt="' + s[2] + ' sample site, ' + s[3] + '" decoding="async" draggable="false"><span>' + s[2] + ", " + s[3] + "</span>";
    deck.appendChild(a); return a;
  });
  var n = cards.length, i = 0;
  var bar = document.createElement("div"); bar.className = "deck-ctl";
  bar.innerHTML = '<button type="button" class="prev" aria-label="Previous site"></button><span class="count" aria-live="polite"></span><button type="button" class="next" aria-label="Next site"></button>';
  var wrap = document.createElement("div"); wrap.className = "deck-wrap"; deck.parentNode.insertBefore(wrap, deck); wrap.appendChild(deck); wrap.appendChild(bar);
  var count = bar.querySelector(".count");
  function place() {
    cards.forEach(function (c, k) {
      var d = (k - i + n) % n;              // 0 = front, 1, 2 behind, the rest wait out of sight
      c.dataset.pos = d < 3 ? d : (d === n - 1 ? "out" : "wait");
      c.tabIndex = d === 0 ? 0 : -1; c.setAttribute("aria-hidden", d === 0 ? "false" : "true");
    });
    count.textContent = (i + 1) + " of " + n + ": " + SITES[i][2];
  }
  function go(step) { i = (i + step + n) % n; place(); }
  bar.querySelector(".prev").onclick = function () { go(-1); };
  bar.querySelector(".next").onclick = function () { go(1); };
  deck.addEventListener("click", function (e) {
    var c = e.target.closest("a"); if (!c || moved) { e.preventDefault(); return; }
    var k = cards.indexOf(c); if (k !== i) { e.preventDefault(); i = k; place(); }
  });
  deck.tabIndex = 0; deck.setAttribute("role", "region"); deck.setAttribute("aria-roledescription", "carousel");
  deck.addEventListener("keydown", function (e) {
    if (e.key === "ArrowRight") { go(1); e.preventDefault(); } if (e.key === "ArrowLeft") { go(-1); e.preventDefault(); }
  });
  // drag / swipe
  var x0 = null, moved = false;
  deck.addEventListener("pointerdown", function (e) { x0 = e.clientX; moved = false; });
  deck.addEventListener("pointermove", function (e) { if (x0 !== null && Math.abs(e.clientX - x0) > 12) moved = true; });
  deck.addEventListener("pointerup", function (e) {
    if (x0 === null) return; var dx = e.clientX - x0; x0 = null;
    if (Math.abs(dx) > 40) go(dx < 0 ? 1 : -1);
    setTimeout(function () { moved = false; }, 0);
  });
  // horizontal trackpad scroll
  var lock = 0;
  deck.addEventListener("wheel", function (e) {
    if (Math.abs(e.deltaX) < Math.abs(e.deltaY) || Math.abs(e.deltaX) < 20) return;
    e.preventDefault(); var t = Date.now(); if (t - lock < 350) return; lock = t; go(e.deltaX > 0 ? 1 : -1);
  }, { passive: false });
  if (reduce) deck.classList.add("still");
  place();
})();
