'use strict';
// Renderer: runs Blender headless on one job at a time (a queue), parses PROGRESS lines and can
// cancel a queued or running job. Pure Node: spawns the blender binary, never a shell.
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');

const PROGRESS_RE = /^PROGRESS\s+(\d{1,3})(?:\s+(.*))?$/;
const JOB_ID_RE = /^[A-Za-z0-9-]{8,64}$/;
const BLENDER_CANDIDATES = [
  'C:\\Program Files\\Blender Foundation\\Blender 5.0\\blender.exe',
  '/Applications/Blender.app/Contents/MacOS/Blender'
];
const DEFAULT_TIMEOUT_MS = 60 * 60 * 1000;
const KILL_GRACE_MS = 5000;
const TAIL_LINES = 30;

function codedError(code, message) {
  return Object.assign(new Error(message), { code });
}

// settings.blenderPath first (must exist), then the usual install locations, then `blender` on PATH.
function findBlender(configured, exists = fs.existsSync) {
  const cfg = String(configured || '').trim();
  if (cfg) {
    if (!exists(cfg)) throw codedError('EBLENDER', `The Blender path in Settings does not exist: ${cfg}`);
    return cfg;
  }
  for (const candidate of BLENDER_CANDIDATES) {
    if (exists(candidate)) return candidate;
  }
  return 'blender';
}

// Parses one stdout line. Returns {pct, message} for PROGRESS lines, or null.
function parseProgress(line) {
  const m = PROGRESS_RE.exec(String(line).trim());
  if (!m) return null;
  const pct = Math.min(100, Math.max(0, Number(m[1])));
  return { pct, message: String(m[2] || '').slice(0, 200) };
}

// The job id is the output file name (<id>.mp4 in videosDir). Keeps every write inside videosDir.
function jobIdOf(job, videosDir) {
  const output = String(job && job.output || '');
  const id = path.basename(output, '.mp4');
  if (!JOB_ID_RE.test(id) || path.extname(output) !== '.mp4' || path.resolve(path.dirname(output)) !== path.resolve(videosDir)) {
    throw new Error('job output must be <videos dir>/<id>.mp4');
  }
  return id;
}

function createRenderer({ dataDir, videoRoot, getBlenderPath, logger, timeoutMs = DEFAULT_TIMEOUT_MS, killGraceMs = KILL_GRACE_MS }) {
  if (!dataDir) throw new Error('createRenderer: dataDir is required');
  if (!videoRoot) throw new Error('createRenderer: videoRoot is required');
  const videosDir = path.join(dataDir, 'videos');
  const jobsDir = path.join(videosDir, 'jobs');
  const scriptPath = path.join(videoRoot, 'blender', 'run.py');
  let queue = [];
  let current = null;

  const log = (level, msg, meta) => logger && logger[level] && logger[level](msg, meta);

  function killChild(entry) {
    const child = entry.child;
    if (!child || child.exitCode !== null || child.signalCode !== null) return;
    child.kill('SIGTERM');
    const t = setTimeout(() => {
      if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL');
    }, killGraceMs);
    if (t.unref) t.unref();
  }

  async function removePartial(output) {
    await fs.promises.rm(output, { force: true }).catch(() => {});
  }

  function runOne(entry) {
    const { id, job } = entry;
    return (async () => {
      await fs.promises.mkdir(jobsDir, { recursive: true });
      await fs.promises.writeFile(path.join(jobsDir, `${id}.json`), JSON.stringify(job, null, 2), 'utf8');
      if (!fs.existsSync(scriptPath)) {
        throw codedError('ESCRIPT', 'The Blender script video/blender/run.py is missing from this build.');
      }
      const blender = findBlender(await getBlenderPath());
      if (entry.cancelled) throw codedError('ECANCELLED', 'render cancelled');
      const args = ['--background', '--python', scriptPath, '--', '--job', path.join(jobsDir, `${id}.json`)];
      log('info', 'video: render started', { id, format: job.format, blender: path.basename(blender) });

      return new Promise((resolve, reject) => {
        let child;
        try {
          child = spawn(blender, args, { stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true });
        } catch (err) {
          reject(codedError('EBLENDER', `Could not start Blender: ${err.message}`));
          return;
        }
        entry.child = child;
        let stdoutBuf = '';
        const tail = [];
        let settled = false;
        const timer = setTimeout(() => { entry.timedOut = true; killChild(entry); }, timeoutMs);
        const finish = (fn) => {
          if (settled) return;
          settled = true;
          clearTimeout(timer);
          entry.child = null;
          fn();
        };
        const onLine = (line) => {
          const p = parseProgress(line);
          if (p) {
            try { entry.onProgress(p); } catch (_) { /* a broken listener must not stop the render */ }
            return;
          }
          if (line.trim()) {
            tail.push(line.trim().slice(0, 300));
            if (tail.length > TAIL_LINES) tail.shift();
          }
        };
        child.stdout.setEncoding('utf8');
        child.stdout.on('data', (chunk) => {
          stdoutBuf += chunk;
          let i;
          while ((i = stdoutBuf.indexOf('\n')) >= 0) {
            onLine(stdoutBuf.slice(0, i));
            stdoutBuf = stdoutBuf.slice(i + 1);
          }
        });
        child.stderr.setEncoding('utf8');
        child.stderr.on('data', (chunk) => {
          for (const line of String(chunk).split(/\r?\n/)) {
            if (line.trim()) {
              tail.push(`stderr: ${line.trim().slice(0, 300)}`);
              if (tail.length > TAIL_LINES) tail.shift();
            }
          }
        });
        child.on('error', (err) => finish(() => {
          const missing = err.code === 'ENOENT';
          reject(missing
            ? codedError('EBLENDER', 'Blender was not found. Install Blender 5.0 or set its path in Settings.')
            : codedError('EBLENDER', `Could not start Blender: ${err.message}`));
        }));
        child.on('close', (code) => finish(async () => {
          if (stdoutBuf) onLine(stdoutBuf);
          if (entry.cancelled) {
            await removePartial(job.output);
            reject(codedError('ECANCELLED', 'render cancelled'));
            return;
          }
          if (entry.timedOut) {
            await removePartial(job.output);
            reject(codedError('ETIMEOUT', `render timed out after ${Math.round(timeoutMs / 60000)} minutes`));
            return;
          }
          if (code !== 0) {
            await removePartial(job.output);
            reject(codedError('EBLENDER', `Blender exited with code ${code}. ${tail.slice(-3).join(' | ')}`.trim()));
            return;
          }
          const st = await fs.promises.stat(job.output).catch(() => null);
          if (!st || st.size === 0) {
            reject(codedError('ENOOUTPUT', 'Blender finished without writing the video.'));
            return;
          }
          resolve({ id, output: job.output, bytes: st.size });
        }));
      });
    })();
  }

  async function pump() {
    if (current || queue.length === 0) return;
    const entry = queue.shift();
    current = entry;
    try {
      const result = await runOne(entry);
      log('info', 'video: render finished', { id: entry.id, bytes: result.bytes });
      entry.resolve(result);
    } catch (err) {
      log(err.code === 'ECANCELLED' ? 'info' : 'warn', `video: render ${err.code === 'ECANCELLED' ? 'cancelled' : 'failed'}`, { id: entry.id, error: err.message });
      entry.reject(err);
    } finally {
      current = null;
      pump();
    }
  }

  // Queues a job. onProgress({pct, message}) is called for each PROGRESS line.
  // Resolves {id, output, bytes}. Rejects with err.code: ECANCELLED, EBLENDER, ESCRIPT, ETIMEOUT, ENOOUTPUT.
  function render(job, onProgress = () => {}) {
    return new Promise((resolve, reject) => {
      let id;
      try {
        id = jobIdOf(job, videosDir);
      } catch (err) {
        reject(err);
        return;
      }
      if ((current && current.id === id) || queue.some((e) => e.id === id)) {
        reject(new Error('this job is already queued'));
        return;
      }
      queue.push({ id, job, onProgress, resolve, reject, child: null, cancelled: false, timedOut: false });
      log('info', 'video: render queued', { id, queued: queue.length });
      pump();
    });
  }

  // Cancels a queued job, or kills a running one. Returns false when the id is not active.
  function cancel(id) {
    const qi = queue.findIndex((e) => e.id === id);
    if (qi >= 0) {
      const [entry] = queue.splice(qi, 1);
      entry.reject(codedError('ECANCELLED', 'render cancelled'));
      return true;
    }
    if (current && current.id === id) {
      current.cancelled = true;
      killChild(current);
      return true;
    }
    return false;
  }

  function cancelAll() {
    for (const id of queue.map((e) => e.id)) cancel(id);
    if (current) cancel(current.id);
  }

  function status() {
    return { running: current ? current.id : null, queued: queue.map((e) => e.id) };
  }

  return { render, cancel, cancelAll, status, scriptPath, videosDir };
}

module.exports = { createRenderer, findBlender, parseProgress, jobIdOf, BLENDER_CANDIDATES };
