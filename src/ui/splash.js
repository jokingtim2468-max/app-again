/* Splash window: shows startup steps sent from main.js. */
(function () {
  'use strict';
  var fill = document.getElementById('splash-fill');
  var status = document.getElementById('splash-status');
  if (!window.api || !window.api.on) return;
  window.api.on('splash:progress', function (p) {
    fill.style.width = Math.max(4, p.pct) + '%';
    status.textContent = p.text + (p.ok ? '' : '...');
  });
})();
