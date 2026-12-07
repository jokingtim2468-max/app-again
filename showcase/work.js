/* Our work gallery. Each entry opens a finished sample site from work/<id>/ in a new tab. */
const SITES = [
  ['pool-service','Pool service','Gulfside Pool Co.','Sarasota','Clear the pool','water'],
  ['pressure-washing','Pressure washing','Gulfside Pressure Co.','Tampa','Blast the driveway','outdoor'],
  ['pool-cage-rescreening','Pool cage rescreening','Heronwood Screen & Cage Co.','Tampa','Re-screen the cage','water'],
  ['fishing-charter','Fishing charter','Keelhaul Light Charters','Charlotte Harbor','Land the one','water'],
  ['boat-detailing','Boat detailing','Saltline Hull Co.','Fort Myers','Bring the hull back','vehicles'],
  ['lawn-care','Lawn care','Palmetto Ridge Lawn Co.','Lakeland','Mow the lawn','outdoor'],
  ['auto-detailing','Auto detailing','Sawgrass Shine Auto Detail','Tampa','Wash the car','vehicles'],
  ['roof-cleaning','Roof cleaning','Tidewater Roof Wash Co.','Sarasota','Lift the streaks','outdoor'],
  ['soft-washing','Soft washing','Mangrove Bay Soft Wash','Fort Myers','Wash the stucco','outdoor'],
  ['hurricane-shutters','Hurricane shutters','Keystone Storm Shutter Co.','Naples','Shutter the house','home'],
  ['paver-sealing','Paver sealing','Coquina Coast Paver Care','Jacksonville','Clean and seal the pavers','outdoor'],
  ['plumbing','Plumbing','Cypress Line Plumbing','Orlando','Stop the leak yourself','home'],
  ['generator-install','Generator installation','Lighthouse Point Generator Co.','Tallahassee','Power the house','home'],
  ['hvac','Heating and air','Sawgrass Air & Heat','Ocala','Fix the AC','home'],
  ['cuban-latin-cafe','Cuban cafe','La Ceiba Cafecito','Tampa','Pour the cafecito','food'],
  ['junk-removal','Junk removal','Seagrape Haul & Clear','Pensacola','Clear the garage','home'],
  ['vacation-rental-cleaning','Vacation rental cleaning','Sandollar Turnover Co.','Destin','Turn the unit','home'],
  ['carpet-grout-cleaning','Carpet and grout cleaning','Pelican Grove Floor Care','Clearwater','Clean the grout','home'],
  ['boat-lift','Boat lifts and docks','Manatee Pass Lift & Dock','Cape Coral','Check the lift','water'],
  ['ceramic-coating','Ceramic coating','Gulf Glaze Coatings','Miami','Prep the panel','vehicles'],
  ['window-tint','Window tint','Sunshield Coast Tint','West Palm Beach','Pick the film','vehicles'],
  ['marine-mechanic','Marine mechanic','Back Bay Outboard Service','Key Largo','Start it yourself','water'],
  ['golf-cart','Golf carts','Fairway Cove Carts','Ocala','Build your cart','vehicles'],
  ['mobile-mechanic','Mobile mechanic','Roadside Palm Mobile Repair','Gainesville','Check the engine bay','vehicles'],
];
const KINDS = { all: 'All', home: 'In the home', outdoor: 'Outside the house', water: 'Pools and water', vehicles: 'Cars and boats', food: 'Food' };
const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
const grid = document.querySelector('.grid'), chips = document.querySelector('.chips');
document.getElementById('count').textContent = SITES.length;
const show = k => {
  grid.innerHTML = SITES.filter(s => k === 'all' || s[5] === k).map(([id, niche, biz, city, game]) => `
    <li class="card"><a href="work/${id}/index.html" target="_blank" rel="noopener">
      <div class="shot"><div class="bar"><i></i><i></i><i></i></div><img src="img/work/${id}.jpg" alt="Home page of the ${esc(niche)} sample site" loading="lazy" width="1280" height="800"></div>
      <div class="meta"><small>${esc(niche)}</small><h3>${esc(biz)}</h3><p>${esc(city)}, Florida</p>
      <p class="game"><span>Game</span>${esc(game)}</p><span class="open">Open the site <b aria-hidden="true">↗</b></span></div>
    </a></li>`).join('');
  chips.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.k === k));
};
chips.innerHTML = Object.entries(KINDS).map(([k, v]) => `<button type="button" data-k="${k}">${v}</button>`).join('');
chips.addEventListener('click', e => { const b = e.target.closest('button'); if (b) show(b.dataset.k); });
show('all');
