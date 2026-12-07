/* Hero deck: three sample sites at a time, shuffling on their own in a random order.
   Pauses while the pointer or keyboard focus is on it, or the tab is hidden. Clicking the front card opens that site. */
(function () {
  var deck = document.querySelector(".deck"); if (!deck || typeof SITES === "undefined") return;
  var reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  var order = SITES.slice();
  for (var j = order.length - 1; j > 0; j--) { var r = Math.floor(Math.random() * (j + 1)), t = order[j]; order[j] = order[r]; order[r] = t; }
  deck.innerHTML = ""; deck.classList.add("live");
  var cards = order.map(function (s) {
    var a = document.createElement("a"); a.href = "work/" + s[0] + "/index.html";
    a.innerHTML = '<img src="img/work/' + s[0] + '.jpg" alt="' + s[2] + ' sample site, ' + s[3] + '" decoding="async" draggable="false"><span>' + s[2] + ", " + s[3] + "</span>";
    deck.appendChild(a); return a;
  });
  var n = cards.length, i = 0, paused = false;
  function place() {
    cards.forEach(function (c, k) {
      var d = (k - i + n) % n;
      c.dataset.pos = d < 3 ? d : (d === n - 1 ? "out" : "wait");
      c.tabIndex = d === 0 ? 0 : -1; c.setAttribute("aria-hidden", d === 0 ? "false" : "true");
    });
  }
  deck.addEventListener("click", function (e) { var c = e.target.closest("a"); if (c && cards.indexOf(c) !== i) e.preventDefault(); });
  ["mouseenter", "focusin"].forEach(function (ev) { deck.addEventListener(ev, function () { paused = true; }); });
  ["mouseleave", "focusout"].forEach(function (ev) { deck.addEventListener(ev, function () { paused = false; }); });
  if (reduce) deck.classList.add("still");
  else setInterval(function () { if (!paused && !document.hidden) { i = (i + 1) % n; place(); } }, 2600);
  place();
})();
