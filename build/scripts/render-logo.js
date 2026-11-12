// Renders build/logo.svg to PNG files with Playwright's Chromium.
// Outputs: build/icon.png (512), build/icons/<N>x<N>.png (linux set),
// build/icon.ico (Windows, PNG-embedded), assets/logo.png (splash).
// Usage: NODE_PATH=/opt/node22/lib/node_modules node build/scripts/render-logo.js
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const root = path.resolve(__dirname, '..', '..');
const svg = fs.readFileSync(path.join(root, 'build', 'logo.svg'), 'utf8');
const SIZES = [16, 24, 32, 48, 64, 128, 256, 512];

async function renderPng(page, size) {
  await page.setViewportSize({ width: size, height: size });
  await page.setContent(
    `<html><body style="margin:0;background:transparent">${svg
      .replace('width="512" height="512"', `width="${size}" height="${size}"`)}</body></html>`
  );
  return page.screenshot({ type: 'png', omitBackground: false, clip: { x: 0, y: 0, width: size, height: size } });
}

function buildIco(images) {
  // images: [{size, png}] — ICO with embedded PNG entries
  const count = images.length;
  const header = Buffer.alloc(6 + count * 16);
  header.writeUInt16LE(0, 0);
  header.writeUInt16LE(1, 2);
  header.writeUInt16LE(count, 4);
  let offset = header.length;
  const datas = [];
  images.forEach((img, i) => {
    const e = 6 + i * 16;
    header.writeUInt8(img.size >= 256 ? 0 : img.size, e);
    header.writeUInt8(img.size >= 256 ? 0 : img.size, e + 1);
    header.writeUInt8(0, e + 2);
    header.writeUInt8(0, e + 3);
    header.writeUInt16LE(1, e + 4);
    header.writeUInt16LE(32, e + 6);
    header.writeUInt32LE(img.png.length, e + 8);
    header.writeUInt32LE(offset, e + 12);
    offset += img.png.length;
    datas.push(img.png);
  });
  return Buffer.concat([header, ...datas]);
}

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ deviceScaleFactor: 1 });
  const out = { };
  for (const s of SIZES) out[s] = await renderPng(page, s);
  await browser.close();

  fs.mkdirSync(path.join(root, 'build', 'icons'), { recursive: true });
  for (const s of SIZES) fs.writeFileSync(path.join(root, 'build', 'icons', `${s}x${s}.png`), out[s]);
  fs.writeFileSync(path.join(root, 'build', 'icon.png'), out[512]);
  fs.writeFileSync(path.join(root, 'assets', 'logo.png'), out[512]);
  const ico = buildIco([16, 32, 48, 256].map((size) => ({ size, png: out[size] })));
  fs.writeFileSync(path.join(root, 'build', 'icon.ico'), ico);
  console.log('wrote icon.png, icons/*.png, icon.ico, assets/logo.png');
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
