/* Video view: plan a shot list, render it with Blender, watch the queue, play and export videos.
 * "Render it" is the owner's yes. Depends on app.js (window.MM). All text goes through textContent. */
(function () {
  'use strict';

  const MM = window.MM;
  const { api, el, $, $$, call, quiet, toast, withBusy } = MM;

  const ACTIVE = ['queued', 'rendering'];
  const PLATFORMS = [['tiktok', 'TikTok'], ['youtube_shorts', 'Shorts'], ['youtube', 'YouTube']];
  const CHAR_ID_RE = /^[a-z][a-z0-9_]{0,31}$/;
  const MAX_CHARACTERS = 8;

  const S = {
    records: new Map(),
    settings: {},
    ready: null,
    plan: null,
    format: '9:16',
    formatChosen: false,
    openCaptions: new Set(),
    gridTimer: null,
  };

  // Event handlers: errors are already shown as toasts by call(), so nothing is left unhandled.
  const safe = (fn) => (...args) => Promise.resolve().then(() => fn(...args)).catch(() => {});

  const baseName = (p) => String(p || '').split(/[\\/]/).pop();
  const videoUrl = (id) => `mmvideo://clip/${encodeURIComponent(id)}`;
  const isVertical = (format) => format === '9:16';
  const formatLabel = (f) => (f === 'both' ? 'Both' : f);

  function secondsLabel(n) {
    const v = Number(n);
    return v > 0 ? `${v.toFixed(1).replace(/\.0$/, '')} s` : '';
  }

  function setSegment(container, value) {
    $$('.seg-btn', container).forEach((b) => {
      const on = b.dataset.format === value;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  // ---------------------------------------------------------------------------
  // Setup: Blender, map, monkeys, default format
  // ---------------------------------------------------------------------------
  function renderSetup() {
    const s = S.settings;
    const r = S.ready;
    const blenderInput = $('#video-blender-path');
    if (document.activeElement !== blenderInput) blenderInput.value = s.blenderPath || '';

    const dl = $('#video-blender-status');
    if (!r) {
      dl.replaceChildren(el('dt', { text: 'Status' }), el('dd', { text: 'Unavailable' }));
    } else {
      const b = r.blender;
      const rows = [
        ['Blender', b.found ? (b.verified ? b.path : 'Found on PATH, not checked') : (b.error || 'Not found')],
        ['Render script', r.scriptFound ? 'Ready' : 'Missing: video/blender/run.py'],
        ['Captions and export', r.ffmpeg ? 'Ready' : 'ffmpeg is missing'],
        ['Queue', r.queue ? `${r.queue.running ? 'rendering' : 'idle'}, ${r.queue.queued.length} waiting` : 'idle'],
      ];
      dl.replaceChildren(...rows.flatMap(([k, v]) => [el('dt', { text: k }), el('dd', { text: v })]));
    }

    const mapPath = r ? r.mapPath : (s.mapPath || '');
    const mapName = $('#video-map-name');
    mapName.textContent = mapPath ? baseName(mapPath) : 'Not set';
    mapName.title = mapPath || '';
    const warnings = r && r.mapWarnings && mapPath ? r.mapWarnings : [];
    const wl = $('#video-map-warnings');
    wl.replaceChildren(...warnings.map((w) => el('li', { text: w })));
    wl.hidden = warnings.length === 0;

    const models = Array.isArray(s.characterModels) ? s.characterModels : [];
    $('#video-characters').replaceChildren(...(models.length
      ? models.map((c) => el('div', { class: 'video-char' }, [
        el('span', { class: 'mono', text: c.id }),
        el('span', { class: 'clip', text: baseName(c.path), title: c.path }),
        el('button', {
          class: 'btn ghost small', type: 'button', text: 'Remove',
          on: { click: safe((e) => removeCharacter(c.id, e.currentTarget)) },
        }),
      ]))
      : [el('p', { class: 'hint', text: 'No monkeys yet. Add at least one to plan a video.' })]));

    const ready = r && r.blender.found && r.scriptFound && r.ffmpeg && mapPath && models.length;
    const status = $('#video-ready');
    status.textContent = ready ? 'Ready to render' : 'Setup needed: see the panels on the right';
    status.dataset.state = ready ? 'ok' : 'off';

    setSegment($('#video-default-format'), s.defaultVideoFormat || '9:16');
    setSegment($('#video-format'), S.format);
  }

  async function saveSettings(patch, button) {
    const run = async () => {
      await call('store.updateSettings', patch);
      await refresh();
    };
    if (button) await withBusy(button, run);
    else await run();
  }

  // The default format is also the composer's starting format, until the owner picks another.
  function applyDefaultFormat() {
    if (!S.formatChosen && S.settings.defaultVideoFormat) S.format = S.settings.defaultVideoFormat;
  }

  async function removeCharacter(id, button) {
    const models = (S.settings.characterModels || []).filter((c) => c.id !== id);
    await saveSettings({ characterModels: models }, button);
  }

  async function addCharacter(e) {
    e.preventDefault();
    const input = $('#video-char-id');
    const id = input.value.trim();
    const models = S.settings.characterModels || [];
    if (!CHAR_ID_RE.test(id)) {
      toast('Use a short id: lowercase letters, digits and _, starting with a letter.', 'error');
      return;
    }
    if (models.some((c) => c.id === id)) {
      toast(`The id ${id} is already used.`, 'error');
      return;
    }
    if (models.length >= MAX_CHARACTERS) {
      toast(`A video can use up to ${MAX_CHARACTERS} monkeys.`, 'error');
      return;
    }
    const file = await api.pickFile('character').catch((err) => { toast(err.message, 'error'); return null; });
    if (!file) return;
    input.value = '';
    await saveSettings({ characterModels: [...models, { id, path: file }] });
  }

  async function chooseMap(button) {
    const file = await api.pickFile('map').catch((err) => { toast(err.message, 'error'); return null; });
    if (!file) return;
    await saveSettings({ mapPath: file }, button);
  }

  async function chooseBlender(button) {
    const file = await api.pickFile('blender').catch((err) => { toast(err.message, 'error'); return null; });
    if (!file) return;
    await saveSettings({ blenderPath: file }, button);
  }

  // ---------------------------------------------------------------------------
  // Plan: idea -> shot list -> owner says yes -> queued renders
  // ---------------------------------------------------------------------------
  function renderPlan() {
    const view = $('#video-plan-view');
    const p = S.plan;
    if (!p) {
      view.hidden = true;
      return;
    }
    view.hidden = false;
    const jobs = (p.jobs || []).map((j) => `${formatLabel(j.format)} ${secondsLabel(j.seconds)}`).join(' + ');
    const origin = p.source === 'llm' ? 'Planned by the local AI' : 'Template plan';
    $('#video-plan-meta').textContent = `${jobs} · ${p.shotCount} shots · ${origin}`;
    $('#video-shots').replaceChildren(...(p.shotLines || []).map((line) => el('li', { text: String(line).replace(/^\d+\.\s*/, '') })));
    const notes = [...(p.warnings || [])];
    if (p.fallbackReason) notes.unshift(`The local AI was not used: ${p.fallbackReason}`);
    $('#video-plan-note').textContent = notes.length ? notes.join(' ') : 'Check the shots. Rendering takes minutes.';
  }

  async function planVideo(e, button) {
    e.preventDefault();
    const textarea = $('#video-form textarea');
    const prompt = textarea.value.trim();
    if (!prompt) {
      toast('Describe the video first.', 'error');
      return;
    }
    await withBusy(button, async () => {
      S.plan = await call('video.plan', { prompt, format: S.format });
      renderPlan();
    });
  }

  async function renderCurrentPlan(button) {
    if (!S.plan) return;
    await withBusy(button, async () => {
      const r = await call('video.renderPlan', S.plan.planId);
      const jobs = r.jobs || [];
      toast(`Queued ${jobs.length} render${jobs.length === 1 ? '' : 's'}. This takes minutes.`, 'success');
      S.plan = null;
      renderPlan();
      jobs.forEach((j) => S.records.set(j.id, j));
      renderQueue();
    });
  }

  // ---------------------------------------------------------------------------
  // Queue: live progress for renders that are not finished
  // ---------------------------------------------------------------------------
  function jobStatusText(r) {
    if (r.status === 'queued') return 'Waiting in the render queue';
    if (r.status === 'rendering') return `${Math.round(r.progress || 0)}% · ${r.message || 'Rendering'}`;
    if (r.status === 'failed') return `Failed: ${r.error || 'unknown error'}`;
    if (r.status === 'cancelled') return 'Cancelled';
    return r.message || '';
  }

  function renderQueue() {
    const rows = [...S.records.values()]
      .filter((r) => r.kind === 'render' && (ACTIVE.includes(r.status) || r.status === 'failed' || r.status === 'cancelled'))
      .sort((a, b) => String(a.createdAt).localeCompare(String(b.createdAt)));
    $('#video-queue-count').textContent = String(rows.filter((r) => ACTIVE.includes(r.status)).length);
    $('#video-queue-empty').hidden = rows.length > 0;
    $('#video-queue').replaceChildren(...rows.map((r) => {
      const active = ACTIVE.includes(r.status);
      const pct = r.status === 'rendering' ? Math.max(2, Math.min(100, Math.round(r.progress || 0))) : 0;
      const action = active
        ? el('button', { class: 'btn ghost small', type: 'button', text: 'Cancel', on: { click: safe((e) => cancelJob(r.id, e.currentTarget)) } })
        : el('button', { class: 'btn ghost small', type: 'button', text: 'Dismiss', on: { click: safe((e) => removeVideo(r.id, e.currentTarget)) } });
      return el('div', { class: 'video-job', dataset: { status: r.status } }, [
        el('div', { class: 'video-job-head' }, [
          el('span', { class: 'video-job-title clip', text: r.title || 'Video', title: r.title || '' }),
          el('span', { class: 'tag', text: formatLabel(r.format) }),
        ]),
        el('div', { class: 'bar-track', role: 'progressbar', 'aria-valuemin': '0', 'aria-valuemax': '100', 'aria-valuenow': String(pct) }, [
          el('div', { class: 'bar-fill', style: `width: ${pct}%` }),
        ]),
        el('div', { class: 'video-job-foot' }, [
          el('span', { class: r.status === 'failed' ? 'hint video-bad' : 'hint', text: jobStatusText(r) }),
          action,
        ]),
      ]);
    }));
  }

  async function cancelJob(id, button) {
    await withBusy(button, async () => {
      const r = await call('video.cancel', id);
      if (r && r.cancelled) toast('Render cancelled.', 'info');
    });
  }

  // ---------------------------------------------------------------------------
  // Videos: players, captions, exports
  // ---------------------------------------------------------------------------
  function renderGrid() {
    const list = [...S.records.values()]
      .filter((r) => r.status === 'done' && (r.kind === 'render' || r.kind === 'captioned'))
      .sort((a, b) => String(b.createdAt).localeCompare(String(a.createdAt)));
    $('#video-count').textContent = String(list.length);
    $('#video-empty').hidden = list.length > 0;
    $('#video-grid').replaceChildren(...list.map(videoCard));
  }

  function scheduleGrid() {
    clearTimeout(S.gridTimer);
    S.gridTimer = setTimeout(renderGrid, 150);
  }

  function videoCard(r) {
    const open = S.openCaptions.has(r.id);
    const sub = [
      el('span', { class: 'tag', text: formatLabel(r.format) }),
      r.kind === 'captioned' ? el('span', { class: 'hint', text: 'Captioned' }) : null,
      el('span', { class: 'hint', text: secondsLabel(r.seconds) }),
    ].filter(Boolean);
    const exportButtons = PLATFORMS.map(([key, label]) => el('button', {
      class: 'btn ghost small', type: 'button', text: `Export ${label}`,
      on: { click: safe((e) => exportFor(r.id, key, e.currentTarget)) },
    }));
    return el('article', { class: 'video-card' + (isVertical(r.format) ? ' is-vertical' : ''), dataset: { id: r.id } }, [
      el('video', { class: 'video-player', controls: true, preload: 'metadata', playsinline: true, src: videoUrl(r.id) }),
      el('div', { class: 'video-meta' }, [
        el('div', { class: 'video-title', text: r.title || 'Video', title: r.title || '' }),
        el('div', { class: 'video-sub' }, sub),
      ]),
      el('div', { class: 'video-actions' }, [
        el('button', { class: 'btn ghost small', type: 'button', text: 'Add captions', on: { click: () => toggleCaptions(r.id) } }),
        ...exportButtons,
        el('button', { class: 'btn ghost small danger', type: 'button', text: 'Remove', on: { click: safe((e) => removeVideo(r.id, e.currentTarget)) } }),
      ]),
      open ? captionForm(r.id) : null,
    ]);
  }

  function toggleCaptions(id) {
    if (S.openCaptions.has(id)) S.openCaptions.delete(id);
    else S.openCaptions.add(id);
    renderGrid();
  }

  function captionForm(id) {
    const form = el('form', { class: 'video-captions' }, [
      el('label', { class: 'field' }, [
        el('span', { text: 'One caption per line. They are spread evenly over the clip.' }),
        el('textarea', { class: 'textarea', rows: '4', maxlength: '1200', placeholder: 'Meet the monkeys\nThey are not walking. They are swinging.' }),
      ]),
      el('div', { class: 'row-end' }, [
        el('button', { class: 'btn primary small', type: 'submit', text: 'Burn captions in' }),
      ]),
    ]);
    form.addEventListener('submit', safe((e) => addCaptions(e, id)));
    return form;
  }

  async function addCaptions(e, id) {
    e.preventDefault();
    const form = e.currentTarget;
    const lines = form.querySelector('textarea').value.split('\n').map((l) => l.trim()).filter(Boolean);
    if (!lines.length) {
      toast('Write at least one caption line.', 'error');
      return;
    }
    await withBusy(form.querySelector('button[type=submit]'), async () => {
      const rec = await call('video.addCaptions', id, lines);
      S.openCaptions.delete(id);
      if (rec) S.records.set(rec.id, rec);
      toast('Captions added. A new copy was saved.', 'success');
      renderGrid();
    });
  }

  async function exportFor(id, platform, button) {
    await withBusy(button, async () => {
      const r = await call('video.exportForPlatform', id, platform);
      toast(`Exported ${baseName(r.path)}`, 'success');
      (r.warnings || []).forEach((w) => toast(w, 'info'));
    });
  }

  async function removeVideo(id, button) {
    await withBusy(button, async () => {
      await call('video.remove', id);
      S.records.delete(id);
      S.openCaptions.delete(id);
      renderQueue();
      renderGrid();
    });
  }

  // ---------------------------------------------------------------------------
  // Refresh and boot
  // ---------------------------------------------------------------------------
  async function refresh() {
    const [settings, ready, list] = await Promise.all([
      quiet('store.getSettings', S.settings),
      quiet('video.readiness', null),
      quiet('video.list', []),
    ]);
    S.settings = settings || {};
    S.ready = ready;
    applyDefaultFormat();
    // The core list is the source of truth; live events between refreshes update the same map.
    S.records = new Map((Array.isArray(list) ? list : []).map((r) => [r.id, r]));
    renderSetup();
    renderQueue();
    renderGrid();
    renderPlan();
  }

  function setup() {
    $('#video-form').addEventListener('submit', safe((e) => planVideo(e, $('#video-plan'))));
    $$('#video-format .seg-btn').forEach((b) => b.addEventListener('click', () => {
      S.format = b.dataset.format;
      S.formatChosen = true;
      setSegment($('#video-format'), S.format);
    }));
    $$('#video-default-format .seg-btn').forEach((b) => b.addEventListener('click', safe(() => saveSettings({ defaultVideoFormat: b.dataset.format }))));
    $('#video-plan-again').addEventListener('click', () => { S.plan = null; renderPlan(); $('#video-form textarea').focus(); });
    $('#video-render').addEventListener('click', safe((e) => renderCurrentPlan(e.currentTarget)));
    $('#video-folder').addEventListener('click', () => api.openVideoFolder().catch((err) => toast(err.message, 'error')));
    $('#video-map-pick').addEventListener('click', safe((e) => chooseMap(e.currentTarget)));
    $('#video-blender-pick').addEventListener('click', safe((e) => chooseBlender(e.currentTarget)));
    $('#video-blender-path').addEventListener('change', safe((e) => saveSettings({ blenderPath: e.currentTarget.value.trim() })));
    $('#video-char-form').addEventListener('submit', safe(addCharacter));

    // Live progress from the main process (forwarded from the renderer's queue).
    api.on('video:progress', (evt) => {
      if (!evt || evt.type !== 'record' || !evt.record) return;
      const rec = evt.record;
      const before = S.records.get(rec.id);
      S.records.set(rec.id, rec);
      renderQueue();
      if (!before || before.status !== rec.status) {
        if (rec.status === 'done' || rec.status === 'failed' || rec.status === 'cancelled') refresh();
        scheduleGrid();
      }
    });
  }

  MM.onBoot.push(setup);
  MM.video = { refresh };
})();
