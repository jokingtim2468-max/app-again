'use strict';
// Named edit styles, as data. plan.js reads pacing, transitions, sfx and music moods; render.js reads
// captions, hook, grade, punch-ins, speed and letterbox. Grades are ffmpeg filter chains (checked by the tests).
// Fonts are OFL families. The bundled font folder is used when it holds the file, otherwise a system Sans.
const path = require('node:path');
const fs = require('node:fs');

const TRANSITIONS = ['cut', 'whip', 'zoom-punch', 'flash', 'glitch'];
const SFX_NAMES = ['whoosh', 'impact', 'riser', 'pop', 'scratch', 'ding'];
const MOOD_IDS = ['tense-pulse', 'upbeat-chiptune', 'lofi-chill', 'cinematic-drone', 'comedic-bounce'];

const STYLES = [
  {
    id: 'mystery-noir',
    name: 'Mystery Noir',
    summary: 'Desaturated, teal shadows, slow suspicious cuts and typewriter captions.',
    moods: ['tense-pulse', 'cinematic-drone'],
    bpm: [84, 100],
    pacing: { avgShotSec: 2.6, minShotSec: 1.6, maxShotSec: 4.0 },
    captions: { font: 'Space Grotesk', size: 0.052, color: '#F2EFE6', outline: '#0A1114', outlineWidth: 3, position: 'lower', animation: 'typewriter', case: 'none', maxWords: 4, enabled: true },
    hook: { font: 'Space Grotesk', size: 0.075, color: '#FFFFFF', outline: '#0A1114', outlineWidth: 4, animation: 'pop' },
    grade: { label: 'desat-teal-noir', filter: 'eq=saturation=0.45:contrast=1.18:brightness=-0.04:gamma=0.95,colorbalance=bs=0.12:bm=0.05:bh=-0.03:rs=-0.03,vignette=PI/5' },
    transitions: ['cut', 'flash'],
    transitionDefault: 'cut',
    punch: { zoom: 1.1, maxPer15s: 3, onPeaks: true },
    speedRamp: { slowMoBeforeHit: 0.5, travelSpeed: 1 },
    sfx: ['riser', 'ding', 'pop'],
    sfxLevel: 0.45,
    music: { gain: 0.42, duckThreshold: 0.06, duckRatio: 5 },
    gameGain: 1,
    letterbox: 0,
    endCard: { seconds: 2, text: null }
  },
  {
    id: 'hype-montage',
    name: 'Hype Montage',
    summary: 'Fast cuts on the beat, saturated grade, pop captions in capitals.',
    moods: ['upbeat-chiptune'],
    bpm: [128, 150],
    pacing: { avgShotSec: 0.9, minShotSec: 0.5, maxShotSec: 1.5 },
    captions: { font: 'Anton', size: 0.06, color: '#FFFFFF', outline: '#000000', outlineWidth: 4, position: 'lower', animation: 'pop', case: 'upper', maxWords: 4, enabled: true },
    hook: { font: 'Anton', size: 0.09, color: '#FFE14D', outline: '#000000', outlineWidth: 5, animation: 'pop' },
    grade: { label: 'hype-saturated', filter: 'eq=saturation=1.45:contrast=1.2:brightness=0.02,unsharp=5:5:0.8:5:5:0.0' },
    transitions: ['cut', 'whip', 'flash'],
    transitionDefault: 'cut',
    punch: { zoom: 1.18, maxPer15s: 3, onPeaks: true },
    speedRamp: { slowMoBeforeHit: 0.6, travelSpeed: 1.5 },
    sfx: ['whoosh', 'impact', 'pop'],
    sfxLevel: 0.6,
    music: { gain: 0.6, duckThreshold: 0.05, duckRatio: 6 },
    gameGain: 1,
    letterbox: 0,
    endCard: { seconds: 1.5, text: null }
  },
  {
    id: 'cozy-chill',
    name: 'Cozy Chill',
    summary: 'Warm grade, long shots, soft lo-fi bed and minimal text.',
    moods: ['lofi-chill'],
    bpm: [70, 88],
    pacing: { avgShotSec: 3.6, minShotSec: 3.0, maxShotSec: 5.0 },
    captions: { font: 'Space Grotesk', size: 0.046, color: '#FFF3E0', outline: '#3A2A1E', outlineWidth: 2, position: 'lower', animation: 'none', case: 'none', maxWords: 4, enabled: true },
    hook: { font: 'Space Grotesk', size: 0.06, color: '#FFF3E0', outline: '#3A2A1E', outlineWidth: 3, animation: 'none' },
    grade: { label: 'warm-soft', filter: 'colorbalance=rm=0.08:gm=0.04:bm=-0.06:rh=0.06:bh=-0.05,eq=gamma=1.06:saturation=0.92' },
    transitions: ['cut', 'whip'],
    transitionDefault: 'cut',
    punch: { zoom: 1.05, maxPer15s: 1, onPeaks: false },
    speedRamp: { slowMoBeforeHit: 1, travelSpeed: 1 },
    sfx: ['pop', 'ding'],
    sfxLevel: 0.35,
    music: { gain: 0.5, duckThreshold: 0.08, duckRatio: 3 },
    gameGain: 1,
    letterbox: 0,
    endCard: { seconds: 2.5, text: null }
  },
  {
    id: 'meme-chaos',
    name: 'Meme Chaos',
    summary: 'Over-saturated, zoom-punch and glitch cuts, loud stings and capital captions.',
    moods: ['comedic-bounce', 'upbeat-chiptune'],
    bpm: [120, 150],
    pacing: { avgShotSec: 0.8, minShotSec: 0.4, maxShotSec: 1.4 },
    captions: { font: 'Anton', size: 0.058, color: '#FFFFFF', outline: '#000000', outlineWidth: 4, position: 'center', animation: 'pop', case: 'upper', maxWords: 4, enabled: true },
    hook: { font: 'Anton', size: 0.085, color: '#7CFF6B', outline: '#000000', outlineWidth: 5, animation: 'pop' },
    grade: { label: 'meme-oversat', filter: 'eq=saturation=1.9:contrast=1.3,hue=h=8' },
    transitions: ['cut', 'zoom-punch', 'glitch', 'flash'],
    transitionDefault: 'zoom-punch',
    punch: { zoom: 1.25, maxPer15s: 3, onPeaks: true },
    speedRamp: { slowMoBeforeHit: 0.4, travelSpeed: 1.5 },
    sfx: ['scratch', 'impact', 'pop', 'ding'],
    sfxLevel: 0.7,
    music: { gain: 0.55, duckThreshold: 0.05, duckRatio: 6 },
    gameGain: 1,
    letterbox: 0,
    endCard: { seconds: 1.5, text: null }
  },
  {
    id: 'cinematic-trailer',
    name: 'Cinematic Trailer',
    summary: 'Letterboxed, teal and orange, slow builds with risers and impacts.',
    moods: ['cinematic-drone'],
    bpm: [60, 80],
    pacing: { avgShotSec: 3.2, minShotSec: 2.0, maxShotSec: 5.0 },
    captions: { font: 'Bebas Neue', size: 0.07, color: '#FFFFFF', outline: '#000000', outlineWidth: 3, position: 'center', animation: 'none', case: 'upper', maxWords: 4, enabled: true },
    hook: { font: 'Bebas Neue', size: 0.1, color: '#FFFFFF', outline: '#000000', outlineWidth: 4, animation: 'pop' },
    grade: { label: 'teal-orange', filter: 'eq=contrast=1.12:saturation=0.85,colorbalance=bs=0.1:bh=-0.08:rh=0.08,vignette=PI/6' },
    transitions: ['cut', 'flash'],
    transitionDefault: 'cut',
    punch: { zoom: 1.08, maxPer15s: 2, onPeaks: true },
    speedRamp: { slowMoBeforeHit: 0.6, travelSpeed: 1 },
    sfx: ['riser', 'impact', 'whoosh'],
    sfxLevel: 0.6,
    music: { gain: 0.5, duckThreshold: 0.05, duckRatio: 5 },
    gameGain: 0.9,
    letterbox: 0.09,
    endCard: { seconds: 2.5, text: null }
  },
  {
    id: 'speedrun',
    name: 'Speedrun',
    summary: 'Sharp grade, slow-mo into the hit, 1.5x on travel, chiptune pulse.',
    moods: ['upbeat-chiptune', 'tense-pulse'],
    bpm: [110, 140],
    pacing: { avgShotSec: 1.4, minShotSec: 0.8, maxShotSec: 2.2 },
    captions: { font: 'JetBrains Mono', size: 0.05, color: '#E8FFE8', outline: '#001A00', outlineWidth: 3, position: 'lower', animation: 'pop', case: 'none', maxWords: 4, enabled: true },
    hook: { font: 'JetBrains Mono', size: 0.07, color: '#7CFF6B', outline: '#001A00', outlineWidth: 4, animation: 'pop' },
    grade: { label: 'sharp-clean', filter: 'eq=saturation=1.1:contrast=1.1,unsharp=3:3:0.5' },
    transitions: ['cut', 'whip'],
    transitionDefault: 'cut',
    punch: { zoom: 1.12, maxPer15s: 3, onPeaks: true },
    speedRamp: { slowMoBeforeHit: 0.6, travelSpeed: 1.5 },
    sfx: ['pop', 'ding', 'whoosh'],
    sfxLevel: 0.5,
    music: { gain: 0.5, duckThreshold: 0.05, duckRatio: 6 },
    gameGain: 1,
    letterbox: 0,
    endCard: { seconds: 1.5, text: null }
  },
  {
    id: 'horror-tension',
    name: 'Horror Tension',
    summary: 'Crushed darks, film grain, slow slow-mo before the hit, glitch stings.',
    moods: ['tense-pulse'],
    bpm: [70, 92],
    pacing: { avgShotSec: 2.2, minShotSec: 1.4, maxShotSec: 3.6 },
    captions: { font: 'Space Grotesk', size: 0.05, color: '#E6E6E6', outline: '#000000', outlineWidth: 3, position: 'lower', animation: 'typewriter', case: 'none', maxWords: 4, enabled: true },
    hook: { font: 'Bebas Neue', size: 0.09, color: '#FF3B3B', outline: '#000000', outlineWidth: 4, animation: 'pop' },
    grade: { label: 'crushed-grain', filter: 'hue=s=0.2,eq=contrast=1.35:brightness=-0.08:gamma=0.85,colorbalance=bs=0.12:gs=0.02:rh=0.1,noise=alls=12:allf=t' },
    transitions: ['cut', 'glitch', 'flash'],
    transitionDefault: 'cut',
    punch: { zoom: 1.15, maxPer15s: 3, onPeaks: true },
    speedRamp: { slowMoBeforeHit: 0.4, travelSpeed: 1 },
    sfx: ['riser', 'impact', 'scratch'],
    sfxLevel: 0.55,
    music: { gain: 0.45, duckThreshold: 0.06, duckRatio: 5 },
    gameGain: 1,
    letterbox: 0,
    endCard: { seconds: 2, text: null }
  },
  {
    id: 'funny-fails',
    name: 'Funny Fails',
    summary: 'Bright grade, bouncy music, pop captions and a quick zoom on the fall.',
    moods: ['comedic-bounce'],
    bpm: [100, 126],
    pacing: { avgShotSec: 1.8, minShotSec: 1.0, maxShotSec: 2.8 },
    captions: { font: 'Space Grotesk', size: 0.055, color: '#FFFFFF', outline: '#111111', outlineWidth: 4, position: 'lower', animation: 'pop', case: 'none', maxWords: 4, enabled: true },
    hook: { font: 'Space Grotesk', size: 0.08, color: '#FFD23F', outline: '#111111', outlineWidth: 4, animation: 'pop' },
    grade: { label: 'bright-pop', filter: 'eq=saturation=1.25:contrast=1.08:brightness=0.03' },
    transitions: ['cut', 'zoom-punch', 'whip'],
    transitionDefault: 'cut',
    punch: { zoom: 1.15, maxPer15s: 3, onPeaks: true },
    speedRamp: { slowMoBeforeHit: 0.6, travelSpeed: 1.25 },
    sfx: ['pop', 'scratch', 'ding'],
    sfxLevel: 0.55,
    music: { gain: 0.5, duckThreshold: 0.05, duckRatio: 6 },
    gameGain: 1,
    letterbox: 0,
    endCard: { seconds: 1.5, text: null }
  },
  {
    id: 'pov-story',
    name: 'POV Story',
    summary: 'Natural grade, a clear arc, typewriter captions and soft flash joins.',
    moods: ['lofi-chill', 'cinematic-drone'],
    bpm: [76, 92],
    pacing: { avgShotSec: 3.0, minShotSec: 2.0, maxShotSec: 4.5 },
    captions: { font: 'Space Grotesk', size: 0.05, color: '#FFFFFF', outline: '#101010', outlineWidth: 3, position: 'lower', animation: 'typewriter', case: 'none', maxWords: 4, enabled: true },
    hook: { font: 'Space Grotesk', size: 0.065, color: '#FFFFFF', outline: '#101010', outlineWidth: 3, animation: 'none' },
    grade: { label: 'natural-warm', filter: 'eq=saturation=0.95:contrast=1.05,colorbalance=rm=0.03:bm=0.02' },
    transitions: ['cut', 'flash'],
    transitionDefault: 'cut',
    punch: { zoom: 1.06, maxPer15s: 2, onPeaks: true },
    speedRamp: { slowMoBeforeHit: 0.7, travelSpeed: 1 },
    sfx: ['pop', 'whoosh'],
    sfxLevel: 0.4,
    music: { gain: 0.45, duckThreshold: 0.07, duckRatio: 4 },
    gameGain: 1,
    letterbox: 0,
    endCard: { seconds: 2, text: null }
  },
  {
    id: 'clean-minimal',
    name: 'Clean Minimal',
    summary: 'Neutral grade, almost no effects, quiet bed and small lower captions.',
    moods: ['lofi-chill'],
    bpm: [80, 96],
    pacing: { avgShotSec: 2.8, minShotSec: 2.0, maxShotSec: 4.0 },
    captions: { font: 'Space Grotesk', size: 0.045, color: '#FFFFFF', outline: '#000000', outlineWidth: 2, position: 'lower', animation: 'none', case: 'none', maxWords: 4, enabled: true },
    hook: { font: 'Space Grotesk', size: 0.055, color: '#FFFFFF', outline: '#000000', outlineWidth: 2, animation: 'none' },
    grade: { label: 'neutral', filter: 'eq=saturation=0.85:contrast=1.02:brightness=0.02' },
    transitions: ['cut'],
    transitionDefault: 'cut',
    punch: { zoom: 1.04, maxPer15s: 1, onPeaks: false },
    speedRamp: { slowMoBeforeHit: 1, travelSpeed: 1 },
    sfx: [],
    sfxLevel: 0,
    music: { gain: 0.4, duckThreshold: 0.08, duckRatio: 3 },
    gameGain: 1,
    letterbox: 0,
    endCard: { seconds: 2, text: null }
  },
  {
    id: 'retro-arcade',
    name: 'Retro Arcade',
    summary: 'Saturated, grainy, chiptune bed, quick whips and arcade blips.',
    moods: ['upbeat-chiptune'],
    bpm: [118, 136],
    pacing: { avgShotSec: 1.2, minShotSec: 0.7, maxShotSec: 2.0 },
    captions: { font: 'Anton', size: 0.058, color: '#FFF27A', outline: '#1A0033', outlineWidth: 4, position: 'lower', animation: 'pop', case: 'upper', maxWords: 4, enabled: true },
    hook: { font: 'Anton', size: 0.085, color: '#5CF2FF', outline: '#1A0033', outlineWidth: 5, animation: 'pop' },
    grade: { label: 'arcade-grain', filter: 'eq=saturation=1.5:contrast=1.15,noise=alls=6:allf=t' },
    transitions: ['cut', 'glitch', 'whip'],
    transitionDefault: 'cut',
    punch: { zoom: 1.12, maxPer15s: 3, onPeaks: true },
    speedRamp: { slowMoBeforeHit: 0.6, travelSpeed: 1.25 },
    sfx: ['pop', 'ding', 'scratch'],
    sfxLevel: 0.6,
    music: { gain: 0.55, duckThreshold: 0.05, duckRatio: 6 },
    gameGain: 1,
    letterbox: 0,
    endCard: { seconds: 1.5, text: null }
  }
];

const BY_ID = new Map(STYLES.map((s) => [s.id, s]));

function getStyle(id) {
  return BY_ID.get(String(id || '')) || null;
}

// Short, JSON-safe view of every style (no filter strings), for the UI and the planner.
function listStyles() {
  return STYLES.map((s) => ({
    id: s.id,
    name: s.name,
    summary: s.summary,
    moods: s.moods.slice(),
    pacing: { ...s.pacing },
    captions: { animation: s.captions.animation, case: s.captions.case, font: s.captions.font },
    transitions: s.transitions.slice(),
    punchZoom: s.punch.zoom
  }));
}

// Bundled fonts: any .ttf/.otf in src/core/editor/fonts. Returns the folder when it has files.
function bundledFontsDir() {
  const dir = path.join(__dirname, 'fonts');
  try {
    return fs.readdirSync(dir).some((n) => /\.(ttf|otf)$/i.test(n)) ? dir : null;
  } catch (_) {
    return null;
  }
}

// The family to ask libass for. A missing OFL font falls back to a system Sans (per the spec).
function resolveFontFamily(family, platform = process.platform) {
  const dir = bundledFontsDir();
  if (dir) {
    const key = String(family || '').replace(/\s+/g, '').toLowerCase();
    const hit = fs.readdirSync(dir).find((n) => n.replace(/[-_\s]/g, '').toLowerCase().startsWith(key));
    if (hit) return { family: String(family), fallback: false, fontsDir: dir };
  }
  const sys = platform === 'linux' ? 'DejaVu Sans' : 'Arial';
  return { family: sys, fallback: true, fontsDir: null, requested: family };
}

module.exports = {
  STYLES,
  TRANSITIONS,
  SFX_NAMES,
  MOOD_IDS,
  getStyle,
  listStyles,
  resolveFontFamily,
  bundledFontsDir
};
