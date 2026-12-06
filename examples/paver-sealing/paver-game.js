/* Paver game stages: 1) clean the grime off the patio (erase), 2) seal it (paint). Uses ServiceGame from service-game.js.
   Every play is different: grime splatters, their tilt and the mud texture's offset are random each time. */

// Dirt and grime: soft splatters, stretched and tilted at random, filled with a real mud photo (img/mud.webp), then lit by the patio photo's own light.
function grimeFill(mudImg) { return (c, W, H, m) => {
  const o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
  g.filter = 'blur(1.5px)';
  for (let i = 0; i < 150; i++) {
    const x = Math.random() * W, y = Math.random() * H, r = 8 + Math.random() * 30;
    g.save(); g.translate(x, y); g.rotate(Math.random() * Math.PI); g.scale(1, .3 + Math.random() * .55);
    const gr = g.createRadialGradient(0, 0, 0, 0, 0, r); gr.addColorStop(0, 'rgba(0,0,0,.9)'); gr.addColorStop(.55, 'rgba(0,0,0,.5)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr; g.fillRect(-r, -r, r * 2, r * 2); g.restore();
  }
  g.filter = 'none';
  g.globalCompositeOperation = 'source-in';
  const pat = g.createPattern(mudImg, 'repeat'), s = 1 + Math.random() * .4, flip = Math.random() < .5 ? -1 : 1;
  pat.setTransform(new DOMMatrix([flip * s, 0, 0, s, Math.random() * 400, Math.random() * 120]));
  g.fillStyle = pat; g.fillRect(0, 0, W, H); g.globalCompositeOperation = 'source-over';
  c.drawImage(settle(o, m), 0, 0);
  c.globalCompositeOperation = 'destination-in'; c.drawImage(m, 0, 0); c.globalCompositeOperation = 'source-over';
}; }

// Sealer: brushing reveals the sealed (deeper, wet-look) version of the same patio photo, kept inside the mask.
function sealPainter(sealedImg) {
  const rv = document.createElement('canvas'), rc = rv.getContext('2d');
  const paint = (c, x, y, r, all, m) => {
    const W = c.canvas.width, H = c.canvas.height;
    if (rv.width !== W) { rv.width = W; rv.height = H; }
    if (all) { rc.fillStyle = '#000'; rc.fillRect(0, 0, W, H); }
    else { const R = r * 1.4, g = rc.createRadialGradient(x, y, 0, x, y, R);
      g.addColorStop(0, 'rgba(0,0,0,.9)'); g.addColorStop(.6, 'rgba(0,0,0,.6)'); g.addColorStop(1, 'rgba(0,0,0,0)');
      rc.globalCompositeOperation = 'lighter'; rc.globalAlpha = .7; rc.fillStyle = g; rc.fillRect(x - R, y - R, R * 2, R * 2); }
    rc.globalAlpha = 1; rc.globalCompositeOperation = 'source-over';
    c.save(); c.globalCompositeOperation = 'source-over'; c.clearRect(0, 0, W, H);
    c.drawImage(sealedImg, 0, 0, W, H);
    c.globalCompositeOperation = 'destination-in'; c.drawImage(rv, 0, 0); c.drawImage(m, 0, 0); c.restore();
  };
  paint.reset = () => { rc.clearRect(0, 0, rv.width, rv.height); };
  return paint;
}

// The sealed look: the same photo, graded deeper with a soft wet sheen in a random place each play.
function sealedCopy(photo, W, H) {
  const o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
  g.filter = 'saturate(1.7) contrast(1.12) brightness(.8)'; g.drawImage(photo, 0, 0, W, H); g.filter = 'none';
  const x = Math.random() * W, lg = g.createLinearGradient(x - 180, 0, x + 180, H);
  lg.addColorStop(0, 'rgba(255,255,255,0)'); lg.addColorStop(.5, 'rgba(255,255,255,.22)'); lg.addColorStop(1, 'rgba(255,255,255,0)');
  g.globalCompositeOperation = 'screen'; g.fillStyle = lg; g.fillRect(0, 0, W, H); g.globalCompositeOperation = 'source-over';
  return o;
}

function pavingStages(mudImg, sealedImg) { return [
  { name: 'Clean the grime', icon: '', hint: 'Scrub the grime off the pavers: drag across the patio. It takes a few passes.', mode: 'erase', radius: 36, goal: .9, strength: .3,
    fill: grimeFill(mudImg) },
  { name: 'Seal', icon: '', hint: 'Brush on the sealer. The colour deepens and the wet-look shine comes up.', mode: 'paint', radius: 40, goal: .6,
    paint: sealPainter(sealedImg) },
]; }
