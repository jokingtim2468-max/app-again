// Plays alert sounds. The app's custom sound for the slot when one is uploaded, else a built-in tone.
import { toneFor } from "./core.js";

chrome.runtime.onMessage.addListener(msg => {
  if (msg.target === "offscreen" && msg.type === "play") play(msg).catch(() => {});
});

async function customSound(url, token) {
  try {
    const r = await fetch(url, { cache: "no-store", headers: { "X-Ext-Token": token } });
    if (!r.ok) return null;
    return URL.createObjectURL(await r.blob());
  } catch (e) {
    return null;
  }
}

async function play({ slot, volume, url, token }) {
  const src = await customSound(url, token);
  if (src) {
    const audio = new Audio(src);
    audio.volume = Math.min(1, Math.max(0, volume));
    audio.onended = () => URL.revokeObjectURL(src);
    await audio.play();
    return;
  }
  tone(slot, volume);
}

function tone(slot, volume) {
  const ctx = new AudioContext();
  const t0 = ctx.currentTime;
  const peak = Math.max(0.001, Math.min(1, volume)) * 0.5;
  for (const n of toneFor(slot)) {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.frequency.value = n.f;
    osc.connect(gain);
    gain.connect(ctx.destination);
    gain.gain.setValueAtTime(0.0001, t0 + n.t);
    gain.gain.exponentialRampToValueAtTime(peak, t0 + n.t + 0.01);
    gain.gain.exponentialRampToValueAtTime(0.0001, t0 + n.t + n.d);
    osc.start(t0 + n.t);
    osc.stop(t0 + n.t + n.d + 0.02);
  }
  setTimeout(() => ctx.close(), 1500);
}
