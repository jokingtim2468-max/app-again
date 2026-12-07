/* Paver stages: 1) clean the grime off the pavers (erase), 2) seal them (paint). Uses ServiceGame and the helpers in service-game.js.
   Grime is the dark film of a real wet-paver photo (img/paver-wet.jpg), not painted blobs: bright stone and wet shine are left out,
   the dark film is kept, and a random window, flip and tilt are used every play. */

// Grime film: keep the dark, dirty parts of a real photo as alpha, lit by the patio's own light (settle) and held inside the paver area (mask).
function grimeFill(dirtImg) { return (c, W, H, m) => {
  const sheet = randomSheet(dirtImg, W, H, null, false);                 // random window, flip, tilt and scale of the real photo
  const g = sheet.getContext('2d'), p = g.getImageData(0, 0, W, H).data;
  // a blurred copy: thin paver joints fade out, broad dark film stays (so the grime does not draw the photo's joint lines on top of this patio)
  const bl = document.createElement('canvas'); bl.width = W; bl.height = H; const bg = bl.getContext('2d');
  bg.filter = 'blur(6px)'; bg.drawImage(sheet, 0, 0); bg.filter = 'none'; const b = bg.getImageData(0, 0, W, H).data;
  for (let i = 0; i < p.length; i += 4) {
    const cover = p[i + 3] / 255;                                         // outside the photo window there is no film
    if (cover === 0) { p[i + 3] = 0; continue; }
    const L = .3 * b[i] + .59 * b[i + 1] + .11 * b[i + 2];
    let a = (118 - L) / 52; a = a < 0 ? 0 : a > 1 ? 1 : a;                // dark film in, wet shine and light stone out
    a *= (.72 + .28 * Math.random()) * cover * Math.min(1, b[i + 3] / 200); // grit, and never past the photo's own edge
    p[i + 3] = a * 255;
  }
  g.putImageData(new ImageData(p, W, H), 0, 0);
  c.drawImage(settle(sheet, m), 0, 0);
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

// Grime: strength .12 per dab, so one drag lifts only part of it and the step takes several drags (or key sweeps with the larger brush).
// Sealer: a narrower brush and an 80% coverage goal, so it takes a full set of strokes across the patio, not one sweep.
function pavingStages(dirtImg, sealedImg) { return [
  { name: 'Clean the grime', icon: '', hint: 'Drag across the pavers to lift the grime. It takes a few passes.', mode: 'erase', radius: 36, goal: .9, strength: .12,
    fill: grimeFill(dirtImg) },
  { name: 'Seal', icon: '', hint: 'Brush on the sealer in strokes until every paver has a full coat. The colour deepens and the wet-look shine comes up.', mode: 'paint', radius: 28, goal: .8,
    paint: sealPainter(sealedImg) },
]; }
