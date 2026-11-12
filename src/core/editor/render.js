'use strict';
// Renders one EDL with a single ffmpeg filter_complex per pass.
//   video  trim/setpts per segment (speed), optional VR crop and deshake, a crop that follows crop_focus
//          (an animated x expression for pans), zoompan for punch-ins, the style grade, the letterbox,
//          then xfade (whip, flash, glitch) or concat for cuts; ASS captions and hook; end-card dim.
//   audio  the same segment cuts on the game audio (atrim, atempo, acrossfade), the music bed with sidechain
//          ducking under the game audio, SFX at their cut times, a limiter, and loudnorm to -14 LUFS.
//          Loudness is two-pass: the audio graph runs once with print_format=json, then the final run
//          applies the measured values (the audio pass is cheap, the video is not run twice).
// Output: H.264 CRF 20, AAC 192k, faststart. Progress comes from -progress pipe:1.
const fs = require('node:fs');
const path = require('node:path');
const { runFfmpeg, lastLines, EditorError } = require('./ff');
const { timelineOf, XFADE } = require('./plan');

const FPS = 30;
const SAMPLE_RATE = 48000;
const TARGET_LUFS = -14;

const fmt = (n) => Number(n).toFixed(3);
const fmt4 = (n) => Number(n).toFixed(4);
const even = (n) => Math.max(2, Math.floor(n / 2) * 2);

function atempoParts(speed) {
  const parts = [];
  let s = speed;
  while (s > 2) { parts.push('atempo=2'); s /= 2; }
  while (s < 0.5) { parts.push('atempo=0.5'); s /= 0.5; }
  if (Math.abs(s - 1) > 1e-6) parts.push(`atempo=${fmt4(s)}`);
  return parts;
}

// Source framing. baseW/baseH is the largest window with the output aspect; the zoom shrinks it.
function framing(srcW, srcH, W, H) {
  const ar = W / H;
  if (srcW / srcH > ar) return { baseW: even(srcH * ar), baseH: even(srcH) };
  return { baseW: even(srcW), baseH: even(srcW / ar) };
}

// Zoom as a zoompan expression: a punch starts above the hold level and eases to it over 0.3 s.
function zoomExpr(seg, transitionName) {
  const hold = seg.zoom;
  const start = transitionName === 'zoom-punch' ? Math.max(hold, 1.35) : (hold > 1 ? hold + 0.2 : hold);
  if (start <= hold + 1e-6) return fmt4(hold);
  const decay = Math.round(0.3 * FPS);
  return `max(${fmt4(hold)},${fmt4(start)}-${fmt4(start - hold)}*on/${decay})`;
}

// Builds the video graph. Returns {filter, labelOut}. Inputs: [0:v].
function videoGraph({ edl, style, timeline, W, H, src, crop, stabilize, hasSubs, fontsDir, assName, endCard }) {
  const segs = edl.segments;
  const n = segs.length;
  const parts = [];
  const srcW = crop ? Math.round(src.width * crop.w) : src.width;
  const srcH = crop ? Math.round(src.height * crop.h) : src.height;
  const { baseW, baseH } = framing(srcW, srcH, W, H);
  parts.push(`[0:v]split=${n}${segs.map((_, i) => `[vs${i}]`).join('')}`);
  segs.forEach((seg, i) => {
    const t = timeline.segs[i];
    const dur = t.dur;
    const ch = [`trim=start=${fmt(seg.src_in)}:end=${fmt(seg.src_out)}`, `setpts=(PTS-STARTPTS)/${fmt4(seg.speed)}`];
    if (crop) ch.push(`crop=in_w*${fmt4(crop.w)}:in_h*${fmt4(crop.h)}:in_w*${fmt4(crop.x)}:in_h*${fmt4(crop.y)}`);
    if (stabilize) ch.push('deshake');
    ch.push(`fps=${FPS}`);
    const fx0 = seg.crop_focus.x;
    const fx1 = (seg.crop_focus_end || seg.crop_focus).x;
    const fy = seg.crop_focus.y;
    const xExpr = fx1 === fx0
      ? `(in_w-out_w)*${fmt4(fx0)}`
      : `(in_w-out_w)*(${fmt4(fx0)}+${fmt4(fx1 - fx0)}*min(t/${fmt(dur)},1))`;
    ch.push(`crop=w=${baseW}:h=${baseH}:x='${xExpr}':y=(in_h-out_h)*${fmt4(fy)}`);
    const punch = seg.zoom > 1 || seg.transition_in === 'zoom-punch';
    if (punch) {
      ch.push(`zoompan=z='${zoomExpr(seg, seg.transition_in)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=${W}x${H}:fps=${FPS}`);
    } else {
      ch.push(`scale=${W}:${H}:flags=lanczos`);
    }
    ch.push('setsar=1');
    if (style.grade && style.grade.filter) ch.push(style.grade.filter);
    if (style.letterbox > 0) {
      const L = fmt4(style.letterbox);
      ch.push(`drawbox=x=0:y=0:w=iw:h=ih*${L}:color=black:t=fill`);
      ch.push(`drawbox=x=0:y=ih*${fmt4(1 - style.letterbox)}:w=iw:h=ih*${L}:color=black:t=fill`);
    }
    ch.push('format=yuv420p');
    parts.push(`[vs${i}]${ch.join(',')}[v${i}]`);
  });
  let cur = 'v0';
  for (let i = 1; i < n; i++) {
    const t = timeline.segs[i];
    const out = `vc${i}`;
    if (t.transition === 'cut') {
      parts.push(`[${cur}][v${i}]concat=n=2:v=1:a=0[${out}]`);
    } else {
      const x = XFADE[t.transition];
      parts.push(`[${cur}][v${i}]xfade=transition=${x.xf}:duration=${fmt(x.d)}:offset=${fmt(t.start)}[${out}]`);
    }
    cur = out;
  }
  let last = cur;
  if (hasSubs) {
    const fontOpt = fontsDir ? `:fontsdir=fonts` : '';
    parts.push(`[${last}]subtitles=filename=${assName}${fontOpt}[vsub]`);
    last = 'vsub';
  }
  if (endCard) {
    const a = fmt(endCard.start);
    const b = fmt(endCard.end);
    parts.push(`[${last}]drawbox=x=0:y=0:w=iw:h=ih:color=black@0.55:t=fill:enable='between(t,${a},${b})'[vend]`);
    last = 'vend';
  }
  parts.push(`[${last}]format=yuv420p[vout]`);
  return parts.join(';');
}

// Audio graph. Inputs: [0:a] source (when present), [1:a] music bed, [2..] SFX files.
function audioGraph({ edl, style, timeline, src, sfxInputs, music, total, measured, mode }) {
  const segs = edl.segments;
  const n = segs.length;
  const parts = [];
  const gain = Number.isFinite(style.gameGain) ? style.gameGain : 1;
  if (src.hasAudio) {
    parts.push(`[0:a]asplit=${n}${segs.map((_, i) => `[as${i}]`).join('')}`);
    segs.forEach((seg, i) => {
      const tempo = atempoParts(seg.speed).map((p) => `,${p}`).join('');
      parts.push(`[as${i}]atrim=start=${fmt(seg.src_in)}:end=${fmt(seg.src_out)},asetpts=PTS-STARTPTS${tempo},aresample=${SAMPLE_RATE},aformat=sample_fmts=fltp:channel_layouts=stereo[ag${i}]`);
    });
    let cur = 'ag0';
    for (let i = 1; i < n; i++) {
      const t = timeline.segs[i];
      const out = `ac${i}`;
      if (t.transition === 'cut') parts.push(`[${cur}][ag${i}]concat=n=2:v=0:a=1[${out}]`);
      else parts.push(`[${cur}][ag${i}]acrossfade=d=${fmt(XFADE[t.transition].d)}:c1=tri:c2=tri[${out}]`);
      cur = out;
    }
    parts.push(`[${cur}]volume=${fmt4(gain)}[agame]`);
  } else {
    parts.push(`anullsrc=channel_layout=stereo:sample_rate=${SAMPLE_RATE},atrim=end=${fmt(total)},asetpts=PTS-STARTPTS[agame]`);
  }
  parts.push(`[agame]asplit=2[agS][agM]`);
  const m = music;
  const musicEnd = m.start + total;
  parts.push(`[1:a]atrim=start=${fmt(m.start)}:end=${fmt(musicEnd)},asetpts=PTS-STARTPTS,aresample=${SAMPLE_RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,volume=${fmt4(m.gain)},afade=t=in:st=0:d=0.3,afade=t=out:st=${fmt(Math.max(0, total - 1))}:d=1[amus]`);
  const st = style.music;
  parts.push(`[amus][agS]sidechaincompress=threshold=${fmt4(st.duckThreshold)}:ratio=${fmt4(st.duckRatio)}:attack=20:release=300[amusD]`);
  const mixIn = ['[agM]', '[amusD]'];
  sfxInputs.forEach((s, k) => {
    const idx = 2 + s.inputIndex;
    parts.push(`[${idx}:a]aresample=${SAMPLE_RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,adelay=${s.ms}:all=1,volume=${fmt4(s.level)}[asf${k}]`);
    mixIn.push(`[asf${k}]`);
  });
  parts.push(`${mixIn.join('')}amix=inputs=${mixIn.length}:duration=first:dropout_transition=0:normalize=0[amix]`);
  parts.push(`[amix]alimiter=limit=0.92:attack=5:release=60,atrim=end=${fmt(total)}[alim]`);
  let loud;
  if (mode === 'measure') {
    loud = `loudnorm=I=${TARGET_LUFS}:TP=-1.5:LRA=11:print_format=json`;
  } else if (measured) {
    loud = `loudnorm=I=${TARGET_LUFS}:TP=-1.5:LRA=11:measured_I=${measured.I}:measured_TP=${measured.TP}:measured_LRA=${measured.LRA}:measured_thresh=${measured.thresh}:offset=${measured.offset}:linear=true:print_format=summary`;
  } else {
    loud = `loudnorm=I=${TARGET_LUFS}:TP=-1.5:LRA=11`;
  }
  parts.push(`[alim]${loud}[aout]`);
  return parts.join(';');
}

// ASS subtitles: Caption (captions, per segment), Hook (first 1.6 s), End (end card text).
function assTime(sec) {
  const cs = Math.round(Math.max(0, sec) * 100);
  const h = Math.floor(cs / 360000);
  const m = Math.floor((cs % 360000) / 6000);
  const s = Math.floor((cs % 6000) / 100);
  const c = cs % 100;
  return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}.${String(c).padStart(2, '0')}`;
}

function assColour(hex) {
  const h = String(hex || '#FFFFFF').replace('#', '').padEnd(6, '0').slice(0, 6);
  return `&H00${h.slice(4, 6)}${h.slice(2, 4)}${h.slice(0, 2)}`.toUpperCase();
}

function assEscape(s) {
  return String(s).replace(/\\/g, '/').replace(/[{}]/g, (c) => (c === '{' ? '(' : ')')).replace(/\r?\n/g, '\\N');
}

function wrapWords(text, maxChars) {
  const out = [];
  let cur = '';
  // Break words longer than a line (e.g. "a/b" or long names) so nothing runs off screen.
  const words = [];
  for (const raw of String(text).split(/\s+/).filter(Boolean)) {
    let w = raw;
    while (w.length > maxChars) {
      const cut = Math.max(w.lastIndexOf('/', maxChars), w.lastIndexOf('-', maxChars));
      const at = cut > 2 ? cut + 1 : maxChars;
      words.push(w.slice(0, at));
      w = w.slice(at);
    }
    if (w) words.push(w);
  }
  for (const w of words) {
    if (!cur) cur = w;
    else if ((cur + ' ' + w).length <= maxChars) cur += ' ' + w;
    else { out.push(cur); cur = w; }
  }
  if (cur) out.push(cur);
  return out.join('\n');
}

function buildAss({ edl, style, timeline, W, H, total, fontFamily, captionsOn }) {
  const vertical = H > W;
  const cap = style.captions;
  const hk = style.hook;
  const capSize = Math.round(cap.size * H);
  const hookSize = Math.round(hk.size * H);
  const endSize = Math.round(0.06 * H);
  const mlr = Math.round(W * 0.07);
  const alignFor = { lower: 2, center: 5, upper: 8 }[cap.position] || 2;
  const marginFor = { lower: Math.round(H * (vertical ? 0.28 : 0.1)), center: 0, upper: Math.round(H * 0.12) }[cap.position] || 0;
  const maxChars = Math.max(8, Math.floor((W - 2 * mlr) / (capSize * 0.68)));
  const hookMax = Math.max(8, Math.floor((W - 2 * mlr) / (hookSize * 0.68)));
  const style_ = (name, size, colour, outline, outlineW, align, mv) =>
    `Style: ${name},${fontFamily},${size},${assColour(colour)},&H000000FF,${assColour(outline)},&H80000000,-1,0,0,0,100,100,0,0,1,${outlineW},0,${align},${mlr},${mlr},${mv},1`;
  const header = [
    '[Script Info]', 'ScriptType: v4.00+', `PlayResX: ${W}`, `PlayResY: ${H}`, 'WrapStyle: 0', 'ScaledBorderAndShadow: yes', '',
    '[V4+ Styles]',
    'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
    style_('Caption', capSize, cap.color, cap.outline, cap.outlineWidth, alignFor, marginFor),
    style_('Hook', hookSize, hk.color, hk.outline, hk.outlineWidth, 5, 0),
    style_('End', endSize, '#FFFFFF', '#000000', 3, 5, 0),
    '',
    '[Events]',
    'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text'
  ];
  const caseOf = (t) => (cap.case === 'upper' ? t.toUpperCase() : t);
  const ev = [];
  const dialogue = (style2, start, end, text) => {
    if (end <= start) return;
    ev.push(`Dialogue: 0,${assTime(start)},${assTime(end)},${style2},,0,0,0,,${text}`);
  };
  const popTag = (animation, base) => (animation === 'pop' ? `{\\fscx70\\fscy70\\t(0,150,\\fscx100\\fscy100)}${base}` : base);
  // Hook text over the first 1.6 s.
  const hookText = caseOf(edl.hook);
  dialogue('Hook', 0, Math.min(1.6, total), popTag(hk.animation, assEscape(wrapWords(hookText, hookMax))));
  if (captionsOn) {
    timeline.segs.forEach((t, i) => {
      const text = edl.segments[i].caption;
      if (!text) return;
      const body = assEscape(wrapWords(caseOf(text), maxChars));
      if (cap.animation === 'typewriter') {
        const plain = caseOf(text);
        const span = Math.min(0.9, t.dur * 0.6);
        const L = plain.length;
        for (let k = 1; k <= L; k++) {
          const s = t.start + (span * (k - 1)) / L;
          const e = k < L ? t.start + (span * k) / L : t.end;
          dialogue('Caption', s, e, assEscape(wrapWords(plain.slice(0, k), maxChars)));
        }
      } else {
        dialogue('Caption', t.start, t.end, popTag(cap.animation, body));
      }
    });
  }
  return header.concat(ev).join('\n') + '\n';
}

// Full render. Returns the timing and loudness details for the log.
async function renderEdit({ edl, style, src, music, sfxFiles, size, workDir, outFile, thumbFile, fontFamily, fontsDir, onProgress, onSpawn, isCancelled, log }) {
  const started = Date.now();
  const { W, H } = size;
  const timeline = timelineOf(edl.segments);
  const total = timeline.total;
  await fs.promises.mkdir(workDir, { recursive: true });
  const assName = 'captions.ass';
  const captionsOn = Boolean(edl.captions && style.captions.enabled);
  await fs.promises.writeFile(path.join(workDir, assName), buildAss({ edl, style, timeline, W, H, total, fontFamily, captionsOn }), 'utf8');
  let fontsCopied = false;
  if (fontsDir) {
    const dst = path.join(workDir, 'fonts');
    await fs.promises.mkdir(dst, { recursive: true });
    for (const f of await fs.promises.readdir(fontsDir)) {
      if (/\.(ttf|otf)$/i.test(f)) await fs.promises.copyFile(path.join(fontsDir, f), path.join(dst, f));
    }
    fontsCopied = true;
  }

  // SFX events at their segment starts.
  const sfxInputs = [];
  const sfxNames = [];
  edl.segments.forEach((seg, i) => {
    if (!seg.sfx || !sfxFiles[seg.sfx]) return;
    sfxInputs.push({ inputIndex: sfxNames.length, ms: Math.round(timeline.segs[i].start * 1000), level: style.sfxLevel || 0.5 });
    sfxNames.push(sfxFiles[seg.sfx]);
  });

  const crop = edl.source && edl.source.crop ? edl.source.crop : null;
  const stabilize = Boolean(edl.source && edl.source.stabilize);
  const inputs = ['-i', src.path, '-stream_loop', '-1', '-i', music.file];
  for (const f of sfxNames) inputs.push('-i', f);

  // Pass 1: loudness measurement (audio only).
  const measureFilter = audioGraph({ edl, style, timeline, src, sfxInputs, music, total, measured: null, mode: 'measure' });
  const t1 = Date.now();
  const meas = await runFfmpeg(['-hide_banner', '-nostdin', '-nostats', '-loglevel', 'info', ...inputs,
    '-filter_complex', measureFilter, '-map', '[aout]', '-f', 'null', '-'], { onSpawn });
  if (isCancelled && isCancelled()) throw cancelled();
  if (meas.code !== 0) throw new EditorError(`audio measurement failed: ${lastLines(meas.stderr)}`, 'RENDER_FAILED');
  const measured = parseLoudnorm(meas.stderr);
  log('info', 'loudness measured', { ms: Date.now() - t1, measured: Boolean(measured), filterChars: measureFilter.length });
  if (onProgress) onProgress({ percent: 8, stage: 'audio', message: 'Measured the mix' });

  // Pass 2: the final render.
  const videoPart = videoGraph({
    edl, style, timeline, W, H, src, crop, stabilize,
    hasSubs: true, fontsDir: fontsCopied, assName, endCard: edl.end_card
      ? { start: Math.max(0, total - edl.end_card.seconds), end: total }
      : null
  });
  const audioPart = audioGraph({ edl, style, timeline, src, sfxInputs, music, total, measured, mode: 'final' });
  const filter = `${videoPart};${audioPart}`;
  const tmpOut = outFile + '.part.mp4';
  const args = ['-hide_banner', '-nostdin', '-loglevel', 'error', '-nostats', '-progress', 'pipe:1', '-y', ...inputs,
    '-filter_complex', filter, '-map', '[vout]', '-map', '[aout]',
    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-r', String(FPS),
    '-c:a', 'aac', '-b:a', '192k', '-ar', String(SAMPLE_RATE), '-t', fmt(total), '-movflags', '+faststart',
    '-f', 'mp4', tmpOut];
  let buffered = '';
  const t2 = Date.now();
  const res = await runFfmpeg(args, {
    cwd: workDir,
    onSpawn,
    onStdout: (chunk) => {
      buffered += chunk;
      const lines = buffered.split('\n');
      buffered = lines.pop();
      for (const line of lines) {
        const m = /^out_time_us=(\d+)/.exec(line.trim());
        if (m && onProgress) {
          const sec = Number(m[1]) / 1e6;
          const pct = Math.max(10, Math.min(95, 10 + Math.round((sec / total) * 85)));
          onProgress({ percent: pct, stage: 'video', message: 'Rendering' });
        }
      }
    }
  });
  if (isCancelled && isCancelled()) {
    await fs.promises.rm(tmpOut, { force: true }).catch(() => {});
    throw cancelled();
  }
  if (res.code !== 0) {
    await fs.promises.rm(tmpOut, { force: true }).catch(() => {});
    throw new EditorError(`render failed: ${lastLines(res.stderr)}`, 'RENDER_FAILED');
  }
  log('info', 'final pass done', { ms: Date.now() - t2, filterChars: filter.length, argCount: args.length, segments: edl.segments.length, totalSec: total });

  // Hook frame thumbnail: the strongest moment, in output time.
  const seg0 = edl.segments[0];
  const peakOut = edl.peak_src !== null && edl.peak_src !== undefined
    ? Math.max(0, Math.min(Math.min(1.5, total), (edl.peak_src - seg0.src_in) / seg0.speed))
    : 0.5;
  const th = await runFfmpeg(['-hide_banner', '-nostdin', '-loglevel', 'error', '-ss', fmt(peakOut), '-i', tmpOut,
    '-frames:v', '1', '-q:v', '3', '-y', thumbFile]);
  if (th.code !== 0) log('warn', 'thumbnail failed', { stderr: lastLines(th.stderr, 1) });

  await fs.promises.rename(tmpOut, outFile);
  if (onProgress) onProgress({ percent: 100, stage: 'done', message: 'Done' });
  return {
    renderMs: Date.now() - started,
    seconds: total,
    loudness: measured,
    thumbnail: th.code === 0,
    filterChars: filter.length,
    timeline: timeline.segs
  };
}

function cancelled() {
  return new EditorError('the render was cancelled', 'ECANCELLED');
}

function parseLoudnorm(stderr) {
  const m = /\{[^{}]*"input_i"[^{}]*\}/.exec(String(stderr || ''));
  if (!m) return null;
  try {
    const j = JSON.parse(m[0]);
    return { I: j.input_i, TP: j.input_tp, LRA: j.input_lra, thresh: j.input_thresh, offset: j.target_offset };
  } catch (_) {
    return null;
  }
}

module.exports = { renderEdit, buildAss, videoGraph, audioGraph, framing, zoomExpr, atempoParts, parseLoudnorm, assColour, assTime };
