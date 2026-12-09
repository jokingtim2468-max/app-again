/* Hero dirty side: the grime and rust laid on the driveway photo, lit by its own light.
   Helpers for the seam in site.js (maskBox, makeShade, stainSheet, settle). Real photos from img/. */
function maskBox(m) { const W = m.width, H = m.height, d = m.getContext('2d', { willReadFrequently: true }).getImageData(0, 0, W, H).data; let x0 = W, y0 = H, x1 = 0, y1 = 0;
  for (let y = 0; y < H; y += 2) for (let x = 0; x < W; x += 2) if (d[(y * W + x) * 4 + 3] > 128) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  return [x0, y0, x1 - x0, y1 - y0]; }
// Light map from the base photo: anything laid on the surface is darker in its shadows and keeps the photo's light.
function makeShade(src) { const W = src.width, H = src.height, o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d', { willReadFrequently: true });
  g.filter = 'grayscale(1) blur(2px)'; g.drawImage(src, 0, 0); g.filter = 'none'; const im = g.getImageData(0, 0, W, H), d = im.data;
  for (let i = 0; i < d.length; i += 4) { const v = 255 * (.66 + .34 * Math.pow(d[i] / 255, .6)); d[i] = d[i + 1] = d[i + 2] = v; } g.putImageData(im, 0, 0); return o; }
// Grime and stains from a real photo: the photo's own darkness becomes opacity, so clean concrete shows through the pale parts.
function stainSheet(img, W, H, box, strength) {
  const o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d', { willReadFrequently: true });
  const [bx, by, bw, bh] = box, flip = Math.random() < .5 ? -1 : 1, rot = (Math.random() - .5) * .12, s = 1.05 + Math.random() * .25;
  g.translate(bx + bw / 2 + (Math.random() - .5) * bw * .06, by + bh / 2 + (Math.random() - .5) * bh * .06);
  g.rotate(rot); g.scale(flip * s, s);
  const f = .6 + Math.random() * .3, sw = img.width * f, sh = img.height * f, sx = Math.random() * (img.width - sw), sy = Math.random() * (img.height - sh);
  g.drawImage(img, sx, sy, sw, sh, -bw / 2, -bh / 2, bw, bh);
  g.setTransform(1, 0, 0, 1, 0, 0);
  const im = g.getImageData(0, 0, W, H), d = im.data;
  for (let i = 0; i < d.length; i += 4) { const lum = .3 * d[i] + .59 * d[i + 1] + .11 * d[i + 2];
    const a = Math.max(0, Math.min(1, (strength[0] - lum) / strength[1])); d[i + 3] = a * 255; }
  g.putImageData(im, 0, 0); return o; }
// Lay the sheet on the slab: lit by the photo's own light, then keep only the slab.
function settle(sheet, m) { const W = sheet.width, H = sheet.height, t = document.createElement('canvas'); t.width = W; t.height = H; const g = t.getContext('2d');
  g.drawImage(sheet, 0, 0); if (m.shade) { g.globalCompositeOperation = 'multiply'; g.drawImage(m.shade, 0, 0); g.globalCompositeOperation = 'destination-in'; g.drawImage(sheet, 0, 0); }
  g.globalCompositeOperation = 'destination-in'; g.drawImage(m, 0, 0); g.globalCompositeOperation = 'source-over'; return t; }
