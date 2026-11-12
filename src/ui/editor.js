/* Editor view: drop or browse a raw recording, plan it (hook, segments, music), render it with progress,
 * open finished edits, rate them, and see the saved feedback. "Render" is the owner's yes.
 * Depends on app.js (window.MM). All text goes through textContent. */
(function () {
  'use strict';

  const MM = window.MM;
  const { api, el, $, call, quiet, toast, withBusy } = MM;

  const FALLBACK_PLATFORMS = ['tiktok', 'youtube_shorts', 'youtube'];
  const PLATFORM_LABELS = { tiktok: 'TikTok', youtube_shorts: 'YouTube Shorts', youtube: 'YouTube' };
  const AUTO_STYLE = { value: '', text: 'Auto: different every time' };

  const S = {
    status: null,
    file: null,            // {path, name}: the recording being planned
    plan: null,            // planView() result shown in the preview
    renderingPlanId: '',   // the plan currently rendering, if any
  };

  // Event handlers: call() has already shown the error as a toast, so nothing is left unhandled.
  const safe = (fn) => (...args) => Promise.resolve().then(() => fn(...args)).catch(() => {});
  const baseName = (p) => String(p || '').split(/[\\/]/).pop();
  const editUrl = (output) => `mmvideo://edit/${encodeURIComponent(baseName(output))}`;
  const platformLabel = (p) => PLATFORM_LABELS[p] || p || '';
  const secondsLabel = (n) => {
    const v = Number(n);
    return v > 0 ? `${v.toFixed(1).replace(/\.0$/, '')} s` : 'not set';
  };
  const dateLabel = (iso) => {
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? '' : d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  };

  // ---------------------------------------------------------------------------
  // Selectors: platform and style
  // ---------------------------------------------------------------------------
  function fillPlatforms(status) {
    const sel = $('#editor-platform');
    const list = status && Array.isArray(status.platforms) && status.platforms.length ? status.platforms : FALLBACK_PLATFORMS;
    const keep = sel.value || (status && status.defaultPlatform) || list[0];
    sel.replaceChildren(...list.map((p) => el('option', { value: p, text: platformLabel(p) })));
    sel.value = list.includes(keep) ? keep : list[0];
  }

  async function fillStyles() {
    const styles = await quiet('editor.styles', []);
    const list = Array.isArray(styles) ? styles : [];
    const sel = $('#editor-style');
    const keep = sel.value;
    sel.replaceChildren(
      el('option', { value: AUTO_STYLE.value, text: AUTO_STYLE.text }),
      ...list.map((s) => el('option', { value: s.id, text: s.name || s.id })),
    );
    sel.value = [...sel.options].some((o) => o.value === keep) ? keep : AUTO_STYLE.value;
  }

  function renderReady() {
    const badge = $('#editor-ready');
    const st = S.status;
    if (!st) {
      badge.textContent = 'Editor status unavailable';
      badge.dataset.state = 'off';
      return;
    }
    if (!st.available) {
      badge.textContent = `Not available: ${st.reason || 'the editor is not installed'}`;
      badge.dataset.state = 'off';
    } else {
      badge.textContent = st.watching ? 'Ready. Watching the folder for new recordings.' : 'Ready.';
      badge.dataset.state = 'ok';
    }
    badge.title = st.watchDir || '';
    $('#editor-analyze').disabled = !st.available;
  }

  // ---------------------------------------------------------------------------
  // Recording: drop or browse. Chosen files are noted as the most recent recording.
  // ---------------------------------------------------------------------------
  function setFile(file) {
    S.file = file;
    $('#editor-file').hidden = !file;
    const name = $('#editor-file-name');
    name.textContent = file ? file.name : '';
    name.title = file ? file.path : '';
    $('#editor-file-meta').textContent = file ? 'Ready to plan' : '';
  }

  async function chooseFile(file) {
    await call('editor.noteFile', file.path, 'app');
    setFile(file);
  }

  async function browse() {
    const picked = await api.editor.pickVideo();
    if (picked) await chooseFile({ path: picked.path, name: picked.name });
  }

  async function onDrop(e) {
    const drop = $('#editor-drop');
    drop.classList.remove('is-over');
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!f) return;
    const p = api.editor.pathForFile(f);
    if (!p) {
      toast('Could not read the path of that file. Use Browse instead.', 'error');
      return;
    }
    await chooseFile({ path: p, name: baseName(p) });
  }

  // ---------------------------------------------------------------------------
  // Plan: analyse and plan (or, with auto-render on, render straight away)
  // ---------------------------------------------------------------------------
  function showProgress(text, pct) {
    $('#editor-progress').hidden = false;
    $('#editor-progress-text').textContent = text;
    const known = typeof pct === 'number' && Number.isFinite(pct);
    const value = known ? Math.max(0, Math.min(100, Math.round(pct))) : 0;
    $('#editor-progress-pct').textContent = known ? `${value}%` : '';
    $('#editor-progress-track').setAttribute('aria-valuenow', String(value));
    $('#editor-progress-bar').style.width = `${value}%`;
  }

  function hideProgress() {
    $('#editor-progress').hidden = true;
  }

  function renderPlanPreview() {
    const p = S.plan;
    const panel = $('#editor-plan');
    panel.hidden = !p;
    if (!p) return;
    $('#editor-plan-style').textContent = p.styleName || p.styleId || 'Style';
    $('#editor-hook').textContent = p.hook || 'No hook';
    const rows = [
      ['Recording', p.fileName || 'not recorded'],
      ['Platform', platformLabel(p.platform) || 'not set'],
      ['Duration', secondsLabel(p.durationSec)],
      ['Segments', String((p.segments || []).length)],
      ['Music mood', p.music || 'none'],
    ];
    $('#editor-plan-kv').replaceChildren(...rows.flatMap(([k, v]) => [el('dt', { text: k }), el('dd', { text: v })]));
    $('#editor-render').disabled = Boolean(S.renderingPlanId);
    drawTimeline(p);
  }

  // Segments as a bar: width = length, colour = speed (cyan faster, amber slower), top strip = zoom.
  function drawTimeline(plan) {
    const canvas = $('#editor-timeline');
    const cssW = canvas.clientWidth || 600;
    const cssH = 64;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(cssW * dpr);
    canvas.height = Math.round(cssH * dpr);
    const ctx = canvas.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, cssW, cssH);
    const css = getComputedStyle(document.documentElement);
    const token = (name, fallback) => css.getPropertyValue(name).trim() || fallback;
    const segs = Array.isArray(plan.segments) ? plan.segments : [];
    if (!segs.length) {
      ctx.fillStyle = token('--text-3', '#5d6b7d');
      ctx.font = '12px ' + token('--font-mono', 'monospace');
      ctx.fillText('No segments in this plan', 12, 36);
      return;
    }
    const end = Math.max(Number(plan.durationSec) || 0, ...segs.map((s) => (Number(s.start) || 0) + (Number(s.duration) || 0)), 0.001);
    const colour = {
      base: token('--emerald-lo', '#0a7a57'),
      fast: token('--cyan', '#22d3ee'),
      slow: token('--amber', '#f59e0b'),
      zoom: token('--emerald-hi', '#34d399'),
    };
    for (const s of segs) {
      const x = ((Number(s.start) || 0) / end) * cssW;
      const w = Math.max(2, ((Number(s.duration) || 0) / end) * cssW - 2);
      const speed = Number(s.speed) || 1;
      const zoom = Number(s.zoom) || 1;
      ctx.fillStyle = speed > 1.05 ? colour.fast : speed < 0.95 ? colour.slow : colour.base;
      ctx.globalAlpha = 0.85;
      ctx.fillRect(x + 1, 12, w, cssH - 24);
      ctx.globalAlpha = 1;
      if (zoom > 1.15) {
        ctx.fillStyle = colour.zoom;
        ctx.fillRect(x + 1, 12, w, 4);
      }
    }
  }

  async function analyze(e, button) {
    e.preventDefault();
    if (!S.file) {
      toast('Drop or browse a recording first.', 'error');
      return;
    }
    const form = $('#editor-form');
    const body = {
      file: S.file.path,
      platform: form.elements.platform.value,
      request: form.elements.request.value.trim(),
      style: $('#editor-style').value,
    };
    await withBusy(button, async () => {
      showProgress('Analysing the recording and planning the edit...', null);
      let summary;
      try {
        summary = await call('editor.startEdit', body);
      } finally {
        if (!summary || !summary.rendering) hideProgress();
      }
      if (!summary) return;
      S.plan = await call('editor.planView', summary.planId);
      renderPlanPreview();
      await refreshPlans();
      if (summary.rendering) {
        S.renderingPlanId = summary.planId;
        showProgress('Rendering...', 0);
        toast('Planned. Rendering now.', 'success');
      } else {
        toast('Planned. Check the plan, then press Render.', 'success');
      }
    });
  }

  async function openPlan(planId) {
    S.plan = await call('editor.planView', planId);
    renderPlanPreview();
  }

  // Render: the owner pressed the button, which is the yes. Runs in the background; progress arrives as events.
  async function renderCurrent(button) {
    if (!S.plan) return;
    await withBusy(button, async () => {
      const r = await call('editor.renderPlan', S.plan.planId);
      if (!r) return;
      S.renderingPlanId = S.plan.planId;
      showProgress('Rendering...', 0);
      $('#editor-render').disabled = true;
      toast('Rendering. This takes a few minutes.', 'info');
    });
  }

  async function restyle(button) {
    if (!S.plan) return;
    await withBusy(button, async () => {
      const r = await call('editor.restyle', S.plan.planId, { style: $('#editor-style').value });
      if (!r) return;
      S.plan = await call('editor.planView', r.planId);
      renderPlanPreview();
      await refreshPlans();
      toast('Re-planned with another style and music. Not rendered yet.', 'success');
    });
  }

  // ---------------------------------------------------------------------------
  // Progress events from the main process
  // ---------------------------------------------------------------------------
  function onEditorEvent(evt) {
    if (!evt) return;
    if (evt.type === 'progress') {
      S.renderingPlanId = evt.planId || S.renderingPlanId;
      showProgress(evt.message || 'Rendering...', evt.percent);
      $('#editor-render').disabled = true;
    } else if (evt.type === 'done') {
      if (!S.renderingPlanId || evt.planId === S.renderingPlanId) {
        S.renderingPlanId = '';
        hideProgress();
        $('#editor-render').disabled = !S.plan;
      }
      toast('Edit ready.', 'success');
      refreshEdits();
      refreshHistory();
      refreshPlans();
    } else if (evt.type === 'error') {
      S.renderingPlanId = '';
      hideProgress();
      $('#editor-render').disabled = false;
      toast(`Edit failed: ${evt.error || 'unknown error'}`, 'error');
    } else if (evt.type === 'watch') {
      toast(`New recording from the watch folder: ${evt.file || ''}. Planning it.`, 'info');
      refreshPlans();
    }
  }

  // ---------------------------------------------------------------------------
  // Recent plans
  // ---------------------------------------------------------------------------
  async function refreshPlans() {
    const plans = await quiet('editor.recentPlans', [], 12);
    const list = Array.isArray(plans) ? plans : [];
    $('#editor-plans').replaceChildren(...list.map((p) => el('li', null, [
      el('span', { class: 'clip', text: p.fileName || 'Recording', title: p.hook || '' }),
      el('span', { class: 'mono', text: p.rendered ? 'rendered' : 'planned' }),
      el('button', { class: 'btn ghost small', type: 'button', text: 'Open', on: { click: safe(() => openPlan(p.planId)) } }),
    ])));
    $('#editor-plans-empty').hidden = list.length > 0;
  }

  // ---------------------------------------------------------------------------
  // Finished edits: inline player, 1-5 rating, notes -> feedback
  // ---------------------------------------------------------------------------
  async function refreshEdits() {
    const list = await quiet('editor.list', []);
    const edits = (Array.isArray(list) ? list : []).filter((e) => e && (e.output || e.outputPath));
    $('#editor-edit-count').textContent = String(edits.length);
    $('#editor-gallery-empty').hidden = edits.length > 0;
    $('#editor-gallery').replaceChildren(...edits.slice(0, 40).map(editCard));
  }

  function editCard(edit) {
    const out = edit.output || edit.outputPath;
    let rating = Number(edit.rating) || 0;
    const starButtons = [1, 2, 3, 4, 5].map((n) => el('button', {
      class: 'star',
      type: 'button',
      text: '★',
      'aria-label': `${n} of 5`,
      'aria-pressed': String(n <= rating),
      on: {
        click: () => {
          rating = n;
          starButtons.forEach((b, i) => b.setAttribute('aria-pressed', String(i + 1 <= rating)));
        },
      },
    }));
    const notes = el('textarea', { class: 'textarea', rows: '2', maxlength: '1000', placeholder: 'What worked, what did not? (optional)' });
    notes.value = edit.notes || '';
    const save = el('button', {
      class: 'btn primary small', type: 'button', text: 'Save feedback',
      on: {
        click: safe(async (e) => {
          if (rating < 1) {
            toast('Pick a rating first.', 'error');
            return;
          }
          await withBusy(e.currentTarget, async () => {
            await call('editor.feedback', edit.id, { rating, notes: notes.value.trim() });
            toast('Feedback saved.', 'success');
            refreshHistory();
          });
        }),
      },
    });
    return el('article', { class: 'editor-card', dataset: { id: String(edit.id || '') } }, [
      el('video', { controls: true, preload: 'metadata', playsinline: true, src: editUrl(out) }),
      el('div', { class: 'video-meta' }, [
        el('div', { class: 'video-title', text: edit.title || baseName(out), title: out }),
        el('div', { class: 'video-sub' }, [
          edit.styleName || edit.styleId ? el('span', { class: 'tag', text: edit.styleName || edit.styleId }) : null,
          el('span', { class: 'hint', text: platformLabel(edit.platform) }),
        ]),
      ]),
      el('div', { class: 'stars', role: 'group', 'aria-label': 'Rating' }, starButtons),
      notes,
      el('div', { class: 'editor-card-foot' }, [save]),
    ]);
  }

  // ---------------------------------------------------------------------------
  // History and learned preferences
  // ---------------------------------------------------------------------------
  function historyRow(h) {
    const rating = Number(h.rating) || 0;
    const tone = rating >= 4 ? 'is-good' : rating && rating <= 2 ? 'is-bad' : '';
    return el('li', null, [
      el('span', { class: 'clip', text: h.title || baseName(h.output || h.outputPath) || 'Edit' }),
      el('span', { class: `mono ${tone}`.trim(), text: rating ? `${rating}/5` : 'not rated' }),
      el('span', { class: 'mono', text: dateLabel(h.createdAt) }),
    ]);
  }

  async function refreshHistory() {
    const ov = await quiet('editor.overview', null);
    if (!ov) return;
    const learned = ov.learned || {};
    const lines = [...(learned.rules || [])];
    if (learned.examples && learned.examples.length) {
      lines.push(`${learned.examples.length} rated edit(s) with notes are kept as examples for the editor.`);
    }
    if (!lines.length) {
      lines.push('No ratings yet. Rate a finished edit: the rating and notes are saved and used as examples.');
    }
    $('#editor-learned').replaceChildren(...lines.map((text) => el('p', { text })));
    const history = Array.isArray(ov.history) ? ov.history : [];
    $('#editor-history').replaceChildren(...history.map(historyRow));
  }

  async function exportTraining(button) {
    await withBusy(button, async () => {
      const r = await call('editor.exportTrainingSet');
      const where = r && (r.path || r.file || r.output);
      toast(where ? `Training set saved: ${baseName(where)}` : 'Training set exported.', 'success');
    });
  }

  // ---------------------------------------------------------------------------
  // Refresh and boot
  // ---------------------------------------------------------------------------
  async function refresh() {
    const status = await quiet('editor.status', null);
    S.status = status;
    renderReady();
    fillPlatforms(status);
    await fillStyles();
    await Promise.all([refreshEdits(), refreshHistory(), refreshPlans()]);
    if (S.plan) renderPlanPreview();
  }

  function setup() {
    const drop = $('#editor-drop');
    drop.addEventListener('click', (e) => {
      if (!e.target.closest('button')) safe(browse)();
    });
    drop.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        safe(browse)();
      }
    });
    drop.addEventListener('dragover', (e) => {
      e.preventDefault();
      drop.classList.add('is-over');
    });
    drop.addEventListener('dragleave', () => drop.classList.remove('is-over'));
    drop.addEventListener('drop', (e) => {
      e.preventDefault();
      safe(onDrop)(e);
    });
    $('#editor-browse').addEventListener('click', safe(browse));
    $('#editor-form').addEventListener('submit', safe((e) => analyze(e, $('#editor-analyze'))));
    $('#editor-render').addEventListener('click', safe((e) => renderCurrent(e.currentTarget)));
    $('#editor-restyle').addEventListener('click', safe((e) => restyle(e.currentTarget)));
    $('#editor-export').addEventListener('click', safe((e) => exportTraining(e.currentTarget)));
    $('#editor-open-watch').addEventListener('click', () => api.editor.openFolder('watch').catch((err) => toast(err.message, 'error')));
    $('#editor-open-out').addEventListener('click', () => api.editor.openFolder('out').catch((err) => toast(err.message, 'error')));
    window.addEventListener('resize', () => {
      if (S.plan && MM.tab === 'editor') drawTimeline(S.plan);
    });
    api.on('editor:progress', onEditorEvent);
  }

  MM.onBoot.push(setup);
  MM.editor = { refresh };
})();
