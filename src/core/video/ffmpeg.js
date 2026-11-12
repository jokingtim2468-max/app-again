'use strict';
// ffmpeg helpers (ffmpeg-static): probing, burned-in captions and platform exports.
// Captions are written as an ASS subtitle file and burned in with the libass `subtitles` filter.
// (The bundled Linux ffmpeg-static build has libass but no drawtext, so drawtext is not used.)
// Arguments go straight to the binary (no shell).
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');

// Export targets. TikTok and YouTube Shorts are vertical 1080x1920; YouTube is 1920x1080.
const PLATFORMS = {
  tiktok: { width: 1080, height: 1920, maxSeconds: 600 },
  youtube_shorts: { width: 1080, height: 1920, maxSeconds: 180 },
  youtube: { width: 1920, height: 1080, maxSeconds: 43200 }
};
const MAX_CAPTIONS = 12;
const MAX_CAPTION_CHARS = 120;

function ffmpegBinary() {
  let bin = null;
  try { bin = require('ffmpeg-static'); } catch (_) { bin = null; }
  if (!bin || !fs.existsSync(bin)) throw new Error('ffmpeg is not available in this build');
  return bin;
}

// Runs ffmpeg and collects the last stderr output. Non-zero exit codes are returned, not thrown.
function runFfmpeg(args, { timeoutMs = 15 * 60 * 1000 } = {}) {
  return new Promise((resolve, reject) => {
    let child;
    try {
      child = spawn(ffmpegBinary(), args, { stdio: ['ignore', 'ignore', 'pipe'], windowsHide: true });
    } catch (err) {
      reject(err);
      return;
    }
    let stderr = '';
    child.stderr.setEncoding('utf8');
    child.stderr.on('data', (chunk) => { stderr = (stderr + chunk).slice(-8000); });
    const timer = setTimeout(() => child.kill('SIGKILL'), timeoutMs);
    child.on('error', (err) => { clearTimeout(timer); reject(err); });
    child.on('close', (code) => { clearTimeout(timer); resolve({ code, stderr }); });
  });
}

const lastLines = (stderr) => String(stderr || '').split(/\r?\n/).filter(Boolean).slice(-3).join(' | ');

// Reads duration and frame size. ffmpeg exits non-zero with no output file, which is expected here.
async function probe(file) {
  if (!fs.existsSync(file)) throw new Error('video file is missing');
  const { stderr } = await runFfmpeg(['-hide_banner', '-i', file]);
  const d = /Duration:\s*(\d+):(\d{2}):(\d{2}(?:\.\d+)?)/.exec(stderr);
  const v = /Video:[^\n]*?,\s*(\d{2,5})x(\d{2,5})[\s,[]/.exec(stderr);
  if (!d || !v) throw new Error('could not read the video (no duration or frame size)');
  return {
    seconds: Number(d[1]) * 3600 + Number(d[2]) * 60 + Number(d[3]),
    width: Number(v[1]),
    height: Number(v[2])
  };
}

// Escapes a filter option value for the filtergraph (the subtitles filename).
function escapeFilterValue(value) {
  return String(value).replace(/\\/g, '/').replace(/([:\\'[\],;])/g, '\\$1');
}

// Word wrap for captions. Words longer than maxChars are split.
function wrapText(text, maxChars) {
  const words = String(text).split(/\s+/).filter(Boolean);
  const lines = [];
  let cur = '';
  for (let word of words) {
    while (word.length > maxChars) {
      if (cur) { lines.push(cur); cur = ''; }
      lines.push(word.slice(0, maxChars));
      word = word.slice(maxChars);
    }
    if (!word) continue;
    if (!cur) cur = word;
    else if ((cur + ' ' + word).length <= maxChars) cur += ' ' + word;
    else { lines.push(cur); cur = word; }
  }
  if (cur) lines.push(cur);
  return lines;
}

// Caption layout by orientation (values are in video pixels, the ASS PlayRes).
// Vertical clips (TikTok, Shorts) keep the caption block above the bottom ~30%, where the
// caption, button and music bar sit, and inside side margins. Horizontal clips use a lower third.
function captionStyle({ width, height }) {
  if (height > width) {
    return {
      fontsize: Math.round(width * 0.06),
      maxChars: 20,
      marginV: Math.round(height * 0.3),
      marginLR: Math.round(width * 0.08)
    };
  }
  return {
    fontsize: Math.round(height * 0.05),
    maxChars: 42,
    marginV: Math.round(height * 0.12),
    marginLR: Math.round(width * 0.06)
  };
}

// Font family for captions. Windows and macOS ship Arial; the Linux build uses DejaVu Sans.
function captionFontName(platform = process.platform) {
  return platform === 'linux' ? 'DejaVu Sans' : 'Arial';
}

function cleanCaptionText(raw) {
  // Drop control characters, keep punctuation and emoji.
  // eslint-disable-next-line no-control-regex
  return String(raw ?? '').replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, MAX_CAPTION_CHARS);
}

// Accepts strings (spread evenly over the clip) or {text, start, end} in seconds.
function normalizeCaptions(captions, seconds) {
  if (!Array.isArray(captions) || captions.length === 0) throw new Error('add at least one caption line');
  if (captions.length > MAX_CAPTIONS) throw new Error(`at most ${MAX_CAPTIONS} caption lines`);
  if (!(seconds > 0)) throw new Error('the video has no duration');
  const n = captions.length;
  const slot = seconds / n;
  return captions.map((c, i) => {
    if (typeof c === 'string') {
      const text = cleanCaptionText(c);
      if (!text) throw new Error(`caption ${i + 1} is empty`);
      return { text, start: i * slot, end: (i + 1) * slot - 0.05 };
    }
    if (!c || typeof c !== 'object') throw new Error(`caption ${i + 1} must be text or {text,start,end}`);
    const text = cleanCaptionText(c.text);
    const start = Number(c.start);
    const end = Number(c.end);
    if (!text) throw new Error(`caption ${i + 1} is empty`);
    if (!Number.isFinite(start) || !Number.isFinite(end) || start < 0 || end <= start || end > seconds + 0.05) {
      throw new Error(`caption ${i + 1} timing must be inside 0-${seconds.toFixed(1)} s`);
    }
    return { text, start, end };
  });
}

// ASS time: h:mm:ss.cc
function assTime(sec) {
  const cs = Math.round(Math.max(0, sec) * 100);
  const h = Math.floor(cs / 360000);
  const m = Math.floor((cs % 360000) / 6000);
  const s = Math.floor((cs % 6000) / 100);
  const c = cs % 100;
  return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}.${String(c).padStart(2, '0')}`;
}

// ASS dialogue text: braces start override tags, backslashes start escapes; newline is \N.
function assText(lines) {
  return lines
    .map((l) => l.replace(/\\/g, '/').replace(/[{}]/g, (ch) => (ch === '{' ? '(' : ')')))
    .join('\\N');
}

// Builds the ASS file: one bold, outlined style, bottom-centered, with the safe-zone margins.
function buildAss({ captions, width, height, fontName }) {
  const st = captionStyle({ width, height });
  const header = [
    '[Script Info]',
    'ScriptType: v4.00+',
    `PlayResX: ${width}`,
    `PlayResY: ${height}`,
    'WrapStyle: 0',
    'ScaledBorderAndShadow: yes',
    '',
    '[V4+ Styles]',
    'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
    `Style: Caption,${fontName},${st.fontsize},&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,0,2,${st.marginLR},${st.marginLR},${st.marginV},1`,
    '',
    '[Events]',
    'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text'
  ];
  const events = captions.map((c) => {
    const lines = wrapText(c.text, st.maxChars);
    return `Dialogue: 0,${assTime(c.start)},${assTime(c.end)},Caption,,0,0,0,,${assText(lines)}`;
  });
  return header.concat(events).join('\n') + '\n';
}

// Burns captions into a copy of the video. Returns the probed size, duration and caption count.
async function captionVideo({ input, output, captions, tmpDir, fontName = captionFontName() }) {
  const info = await probe(input);
  const lines = normalizeCaptions(captions, info.seconds);
  await fs.promises.mkdir(tmpDir, { recursive: true });
  const assFile = path.join(tmpDir, `captions-${process.pid}-${Date.now()}.ass`);
  try {
    await fs.promises.writeFile(assFile, buildAss({ captions: lines, width: info.width, height: info.height, fontName }), 'utf8');
    const { code, stderr } = await runFfmpeg([
      '-hide_banner', '-y', '-i', input,
      '-vf', `subtitles=filename=${escapeFilterValue(assFile)}`,
      '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p',
      '-c:a', 'copy', '-movflags', '+faststart', output
    ]);
    if (code !== 0) throw new Error(`ffmpeg failed while adding captions: ${lastLines(stderr)}`);
    return { ...info, lines: lines.length };
  } finally {
    await fs.promises.rm(assFile, { force: true }).catch(() => {});
  }
}

// Re-encodes for a platform: exact frame size, letterboxed when the aspect ratio differs.
async function exportForPlatform({ input, output, platform }) {
  const spec = PLATFORMS[platform];
  if (!spec) throw new Error('platform must be tiktok, youtube_shorts or youtube');
  const info = await probe(input);
  const { width: W, height: H } = spec;
  const vf = `scale=${W}:${H}:force_original_aspect_ratio=decrease,pad=${W}:${H}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps=30`;
  const { code, stderr } = await runFfmpeg([
    '-hide_banner', '-y', '-i', input,
    '-vf', vf,
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p',
    '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', output
  ]);
  if (code !== 0) throw new Error(`ffmpeg failed while exporting: ${lastLines(stderr)}`);
  const warnings = [];
  if (info.seconds > spec.maxSeconds) warnings.push(`This clip is ${Math.round(info.seconds)} s; ${platform} accepts up to ${spec.maxSeconds} s.`);
  const sourceVertical = info.height > info.width;
  const targetVertical = H > W;
  if (sourceVertical !== targetVertical) warnings.push('The aspect ratio differs from the target, so the clip is letterboxed with black bars.');
  return { width: W, height: H, seconds: info.seconds, warnings };
}

module.exports = {
  probe,
  captionVideo,
  exportForPlatform,
  normalizeCaptions,
  buildAss,
  captionStyle,
  captionFontName,
  assTime,
  assText,
  wrapText,
  escapeFilterValue,
  ffmpegBinary,
  PLATFORMS
};
