/* Our work gallery. Each entry opens a finished sample site from work/<id>/ in a new tab. */
const wo = id => 'WO-' + String(101 + SITES.findIndex(s => s[0] === id)).padStart(4, '0');
const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
const grid = document.querySelector('.grid'), chips = document.querySelector('.chips');
document.getElementById('count').textContent = SITES.length;
const show = k => {
  grid.innerHTML = SITES.filter(s => k === 'all' || s[5] === k).map(([id, niche, biz, city, game]) => `
    <li class="card"><a href="work/${id}/index.html" target="_blank" rel="noopener">
      <div class="shot"><div class="bar"><i></i><i></i><i></i></div><img src="img/work/${id}.jpg" alt="Home page of the ${esc(niche)} sample site" loading="lazy" width="1280" height="800"></div>
      <div class="meta"><small>${wo(id)} &nbsp;${esc(niche)}</small><h3>${esc(biz)}</h3><p>${esc(city)}, Florida</p>
      <p class="game">The game: ${esc(game)}</p><span class="open">Open the site</span></div>
    </a></li>`).join('');
  chips.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.k === k));
};
chips.innerHTML = Object.entries(KINDS).map(([k, v]) => `<button type="button" data-k="${k}">${v}</button>`).join('');
chips.addEventListener('click', e => { const b = e.target.closest('button'); if (b) show(b.dataset.k); });
show('all');
