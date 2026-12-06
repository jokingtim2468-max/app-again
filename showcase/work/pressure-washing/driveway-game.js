/* "Blast the driveway": three real service steps on a real photo of a clean driveway.
   Every layer of grime is a real photo (see CREDITS.md), used as a random window, flip and tilt each play.
   The wand stage erases in flat stripes, like a surface cleaner pass. */
function drivewayStages(imgs) {
  const { grime, rust, mildewTex } = imgs;
  // Dirt on the slab: the photo's own dark patches become the grime, and pale concrete stays see-through.
  const grimeFill = (c, W, H, m) => {
    const box = maskBox(m), sheet = stainSheet(pick(grime), W, H, box, [190, 120]), g = sheet.getContext('2d');
    // a few extra random dark stains per play, sized and placed at random inside the slab
    for (let k = 0, n = 3 + (Math.random() * 4 | 0); k < n; k++) {
      const x = box[0] + Math.random() * box[2], y = box[1] + Math.random() * box[3], r = 30 + Math.random() * 90;
      const gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, 'rgba(60,55,48,.42)'); gr.addColorStop(1, 'rgba(60,55,48,0)');
      g.save(); g.translate(x, y); g.scale(1, .6 + Math.random() * .5); g.translate(-x, -y); g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2); g.restore(); }
    c.drawImage(settle(sheet, m), 0, 0); };
  // Oil and rust: the same idea with the stain photo (darker = more stain).
  const rustFill = (c, W, H, m) => c.drawImage(settle(stainSheet(pick(rust), W, H, maskBox(m), [205, 130]), m), 0, 0);
  // Black mildew along the curb: a band at the bottom of the slab, starting at a random end, filled with the tinted texture.
  const edgeFill = (c, W, H, m) => {
    const box = maskBox(m), o = document.createElement('canvas'); o.width = W; o.height = H; const g = o.getContext('2d');
    const fromLeft = Math.random() < .5, band = box[1] + box[3] * .7;
    for (let i = 0; i < 260; i++) {
      const t = Math.pow(Math.random(), 1.5), x = fromLeft ? box[0] + t * box[2] : box[0] + box[2] - t * box[2];
      const y = band + Math.pow(Math.random(), .7) * (box[1] + box[3] - band), r = 8 + Math.random() * 24;
      const gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, 'rgba(0,0,0,.8)'); gr.addColorStop(.6, 'rgba(0,0,0,.5)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
      g.save(); g.translate(x, y); g.scale(2.2, 1); g.translate(-x, -y); g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2); g.restore(); }
    g.globalCompositeOperation = 'source-in'; g.fillStyle = g.createPattern(mildewTex, 'repeat'); g.fillRect(0, 0, W, H);
    c.drawImage(settle(o, m), 0, 0); };
  return [
    { name: 'Spray the grime', icon: '💦', hint: 'Wand the slab. Drag across the driveway to lift the road grime.', mode: 'erase', wand: true, radius: 40, goal: .9, strength: 1, fill: grimeFill },
    { name: 'Oil and rust', icon: '🛢️', hint: 'Make a few passes over the oil and rust stains.', mode: 'erase', wand: true, radius: 34, goal: .85, strength: .6, fill: rustFill },
    { name: 'Curb mildew', icon: '🌿', hint: 'Strip the black mildew along the curb. The water runs off the edge.', mode: 'erase', wand: true, rinse: true, radius: 30, goal: .85, strength: .8, fill: edgeFill },
  ];
}
