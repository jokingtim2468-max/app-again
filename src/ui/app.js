/* Marketing Master - renderer (vanilla JS, no framework).
 * All user-provided text is written with textContent, never innerHTML. */
(function () {
  'use strict';

  const api = window.api;

  // Core method names, dotted paths resolved by main.js. Change here only.
  const M = {
    getSettings: 'store.getSettings',
    saveSettings: 'store.updateSettings',
    listLeads: 'leads.listAll',
    listDrafts: 'drafts.list',
    listAnnouncements: 'announce.triggers.list',
    llmAvailable: 'llm.isAvailable',
    testOllama: 'llm.listModels',
    ytSearch: 'leads.youtube.search',
    ttImport: 'leads.tiktok.importFromText',
    ttSearchUrls: 'leads.tiktok.searchUrls',
    dcImport: 'leads.discord.importFromText',
    addCompose: 'announce.triggers.submit',
    updateAnnouncement: 'announce.triggers.updateText',
    publishAnnouncement: 'announce.triggers.publish',
    triggersStart: 'announce.triggers.start',
    triggersStop: 'announce.triggers.stop',
    triggersStatus: 'announce.triggers.status',
    generateDraft: 'drafts.generate',
    updateDraft: 'drafts.update',
    setDraftStatus: 'drafts.setStatus',
    recentLogs: 'logger.getRecent',
    convList: 'conversations.list',
    convGet: 'conversations.get',
    convCreate: 'conversations.create',
    convRename: 'conversations.rename',
    convRemove: 'conversations.remove',
    convSearch: 'conversations.search',
    skillList: 'skills.list',
    skillGet: 'skills.get',
    skillSave: 'skills.save',
    skillRemove: 'skills.remove',
    testDiscord: 'announce.discordWebhook.test',
    testTelegram: 'announce.telegram.test',
    remoteStart: 'remote.start',
    remoteStop: 'remote.stop',
    remoteStatus: 'remote.status',
  };

  const PLATFORMS = ['youtube', 'tiktok', 'discord'];
  const DRAFT_STATES = ['draft', 'approved', 'sent', 'replied'];

  // Search URL builders for the Browser quick buttons. `q` is URL-encoded.
  const SITES = [
    { key: 'tiktok', label: 'TikTok', url: (q) => `https://www.tiktok.com/search?q=${q}` },
    { key: 'youtube', label: 'YouTube', url: (q) => `https://www.youtube.com/results?search_query=${q}` },
    { key: 'disboard', label: 'Disboard', url: (q) => `https://disboard.org/search?keyword=${q}` },
    { key: 'topgg', label: 'top.gg', url: (q) => `https://top.gg/search?q=${q}` },
    { key: 'discord', label: 'Discord servers', url: (q) => `https://discord.com/servers?q=${q}` },
  ];

  const SETTINGS_SCHEMA = [
    { group: 'General', fields: [
      { key: 'gameName', label: 'Game name', type: 'text' },
      { key: 'gamePitch', label: 'Game pitch (one or two sentences)', type: 'text' },
      { key: 'keywords', label: 'Search keywords (comma separated)', type: 'list' },
      { key: 'autoPostAnnouncements', label: 'Post announcements without approval', type: 'bool' },
    ] },
    { group: 'Local AI (Ollama)', fields: [
      { key: 'ollamaUrl', label: 'Ollama URL', type: 'text', placeholder: 'http://127.0.0.1:11434' },
      { key: 'ollamaModel', label: 'Model', type: 'text', placeholder: 'qwen3:4b' },
    ] },
    { group: 'YouTube (optional)', fields: [
      { key: 'youtubeApiKey', label: 'YouTube Data API key', type: 'secret' },
    ] },
    { group: 'Discord', fields: [
      { key: 'discordWebhookUrl', label: 'Announcement webhook URL', type: 'secret' },
    ] },
    { group: 'Telegram', fields: [
      { key: 'telegramBotToken', label: 'Bot token', type: 'secret' },
      { key: 'telegramOwnerChatId', label: 'Owner chat ID (only this chat can send commands)', type: 'text' },
      { key: 'telegramChannelId', label: 'Channel ID for posts', type: 'text' },
    ] },
    { group: 'Editor (raw recordings)', fields: [
      { key: 'musicDir', label: 'Music folder: your own or royalty-free tracks only', type: 'text' },
      { key: 'editorDefaultPlatform', label: 'Default platform (for example tiktok)', type: 'text', placeholder: 'tiktok' },
      { key: 'editorWatchDir', label: 'Watch folder for recordings (empty uses the default folder)', type: 'text' },
      { key: 'editorAutoRender', label: 'Render right after planning (skip the "Render it?" step)', type: 'bool' },
    ] },
    { group: 'Remote agent', fields: [
      { key: 'remoteAgentEnabled', label: 'Start the remote agent when the app opens', type: 'bool' },
      { key: 'discordBotToken', label: 'Discord bot token', type: 'secret' },
      { key: 'discordOwnerUserId', label: 'Your Discord user ID (only this user can send commands)', type: 'text' },
      { key: 'discordGuildId', label: 'Discord server ID (for mentions and member search)', type: 'text' },
      { key: 'discordAnnounceChannelId', label: 'Discord announcement channel ID', type: 'text' },
      { key: 'whisperModel', label: 'Voice model (Whisper)', type: 'text', placeholder: 'onnx-community/whisper-base' },
      { key: 'whisperLanguage', label: 'Voice language (auto, or a code such as en)', type: 'text', placeholder: 'auto' },
    ] },
    { group: 'Email', fields: [
      { key: 'smtp.host', label: 'SMTP host', type: 'text' },
      { key: 'smtp.port', label: 'SMTP port', type: 'number' },
      { key: 'smtp.user', label: 'SMTP user', type: 'text' },
      { key: 'smtp.pass', label: 'SMTP password', type: 'secret' },
      { key: 'smtp.from', label: 'From address', type: 'text' },
      { key: 'imap.host', label: 'IMAP host', type: 'text' },
      { key: 'imap.port', label: 'IMAP port', type: 'number' },
      { key: 'imap.user', label: 'IMAP user', type: 'text' },
      { key: 'imap.pass', label: 'IMAP password', type: 'secret' },
      { key: 'allowedEmailSender', label: 'Allowed sender address (only this one can send commands)', type: 'text' },
    ] },
  ];

  // ---------------------------------------------------------------------------
  // Helpers
  // ---------------------------------------------------------------------------
  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  function el(tag, props, children) {
    const node = document.createElement(tag);
    if (props) {
      for (const [k, v] of Object.entries(props)) {
        if (v === undefined || v === null || v === false) continue;
        if (k === 'class') node.className = v;
        else if (k === 'text') node.textContent = String(v);
        else if (k === 'on') for (const [ev, fn] of Object.entries(v)) node.addEventListener(ev, fn);
        else if (k === 'dataset') for (const [dk, dv] of Object.entries(v)) node.dataset[dk] = dv;
        else if (k === 'value') node.value = v;
        else if (k === 'checked') node.checked = Boolean(v);
        else if (k === 'disabled') node.disabled = Boolean(v);
        else node.setAttribute(k, v === true ? '' : String(v));
      }
    }
    for (const c of [].concat(children || [])) {
      if (c === null || c === undefined || c === false) continue;
      node.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
    }
    return node;
  }

  function fmtNum(n) {
    if (n === null || n === undefined || n === '') return '-';
    const v = Number(n);
    if (!Number.isFinite(v)) return '-';
    if (v >= 1e6) return (v / 1e6).toFixed(1).replace(/\.0$/, '') + 'M';
    if (v >= 1e3) return (v / 1e3).toFixed(1).replace(/\.0$/, '') + 'k';
    return String(Math.round(v));
  }

  function fmtTime(ts) {
    if (!ts) return '';
    const d = new Date(ts);
    return Number.isNaN(d.getTime()) ? String(ts) : d.toLocaleString();
  }

  let toastTimer = null;
  function toast(message, kind) {
    const box = $('#toasts');
    const item = el('div', { class: 'toast ' + (kind || 'info'), role: 'status' }, [message]);
    box.appendChild(item);
    // The native browser view sits above the DOM, so mirror the message there.
    if (currentTab === 'browser') setBrowserStatus(message, kind);
    requestAnimationFrame(() => item.classList.add('is-shown'));
    setTimeout(() => {
      item.classList.remove('is-shown');
      setTimeout(() => item.remove(), 300);
    }, kind === 'error' ? 6000 : 3200);
    if (toastTimer) clearTimeout(toastTimer);
  }

  // Calls a core method. Shows a toast on failure and rethrows.
  async function call(path, ...args) {
    try {
      return await api.call(path, ...args);
    } catch (err) {
      toast(err && err.message ? err.message : 'Something went wrong', 'error');
      throw err;
    }
  }

  // Same as call() but never shows a toast; returns fallback on failure.
  async function quiet(path, fallback, ...args) {
    try {
      return await api.call(path, ...args);
    } catch (_) {
      return fallback;
    }
  }

  function setBusy(button, busy) {
    if (!button) return;
    button.disabled = busy;
    button.classList.toggle('is-busy', busy);
  }

  async function withBusy(button, fn) {
    setBusy(button, true);
    try {
      return await fn();
    } finally {
      setBusy(button, false);
    }
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (_) {
      const ta = el('textarea', { class: 'clip-helper' });
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand('copy');
      ta.remove();
      return ok;
    }
  }

  function countOf(v) {
    if (typeof v === 'number') return v;
    if (Array.isArray(v)) return v.length;
    return null;
  }

  function getPath(obj, path) {
    return path.split('.').reduce((o, k) => (o == null ? undefined : o[k]), obj);
  }

  function setPath(obj, path, value) {
    const keys = path.split('.');
    let o = obj;
    keys.slice(0, -1).forEach((k) => {
      if (!o[k] || typeof o[k] !== 'object') o[k] = {};
      o = o[k];
    });
    o[keys[keys.length - 1]] = value;
  }

  // Dotted helpers for settings keywords (accepts array or comma string).
  function keywordList(settings) {
    const raw = settings && settings.keywords;
    const list = Array.isArray(raw) ? raw : String(raw || '').split(',');
    return list.map((s) => String(s).trim()).filter(Boolean);
  }

  // ---------------------------------------------------------------------------
  // Shell: tabs, window controls, status badges
  // ---------------------------------------------------------------------------
  let currentTab = 'chat';

  // Each view refreshes every time it becomes active.
  function showTab(name) {
    const prev = currentTab;
    if (prev === 'browser' && name !== 'browser') Scout.leave();
    currentTab = name;
    $$('.tab').forEach((t) => {
      const on = t.dataset.tab === name;
      t.classList.toggle('is-active', on);
      if (on) t.setAttribute('aria-current', 'page'); else t.removeAttribute('aria-current');
    });
    $$('.view').forEach((v) => v.classList.toggle('is-active', v.dataset.view === name));
    $('.content').classList.toggle('is-chat', name === 'chat');
    if (name === 'browser') Scout.enter();
    refreshView(name);
  }

  function refreshView(name) {
    const fn = VIEWS[name];
    if (fn && fn.refresh) fn.refresh();
  }

  function setOllamaBadge(state, text) {
    const badge = $('#ollama-badge');
    badge.dataset.state = state;
    $('.badge-text', badge).textContent = text;
  }

  async function checkOllama() {
    const ok = await quiet(M.llmAvailable, false);
    setOllamaBadge(ok ? 'ok' : 'off', ok ? 'Ollama: running' : 'Ollama: offline (templates)');
    return ok;
  }

  function setUpdateLine(text) {
    $('#update-line').textContent = text;
  }

  function setupWindowControls() {
    $$('[data-win]').forEach((btn) => {
      btn.addEventListener('click', () => api.win[btn.dataset.win]());
    });
  }

  function setupTabs() {
    $$('.tab').forEach((t) => t.addEventListener('click', () => showTab(t.dataset.tab)));
  }

  // ---------------------------------------------------------------------------
  // Dashboard
  // ---------------------------------------------------------------------------
  const Dashboard = {
    async refresh() {
      const [leads, drafts, announcements] = await Promise.all([
        quiet(M.listLeads, []),
        quiet(M.listDrafts, []),
        quiet(M.listAnnouncements, []),
      ]);
      const counts = Object.fromEntries(PLATFORMS.map((p) => [p, 0]));
      for (const lead of leads) {
        if (counts[lead.platform] !== undefined) counts[lead.platform] += 1;
      }
      const stats = $('#dash-stats');
      stats.replaceChildren(...PLATFORMS.map((p) => el('article', { class: 'panel stat stat-' + p }, [
        el('span', { class: 'label-sm', text: p === 'youtube' ? 'YouTube' : p === 'tiktok' ? 'TikTok' : 'Discord' }),
        el('strong', { class: 'mono big', text: fmtNum(counts[p]) }),
        el('span', { class: 'hint', text: 'leads' }),
      ])));

      const byState = Object.fromEntries(DRAFT_STATES.map((s) => [s, 0]));
      for (const d of drafts) if (byState[d.status] !== undefined) byState[d.status] += 1;
      const max = Math.max(1, ...Object.values(byState));
      $('#dash-drafts').replaceChildren(...DRAFT_STATES.map((s) => el('div', { class: 'bar-row' }, [
        el('span', { class: 'bar-label', text: s }),
        el('div', { class: 'bar-track' }, [
          el('div', { class: 'bar-fill', style: `width:${(byState[s] / max) * 100}%` }),
        ]),
        el('span', { class: 'mono', text: String(byState[s]) }),
      ])));

      const pending = announcements.filter((a) => a.status === 'pending');
      $('#dash-announce').replaceChildren(
        pending.length
          ? el('p', { class: 'mono big', text: String(pending.length) })
          : el('p', { class: 'hint', text: 'Nothing waiting for approval.' }),
        ...pending.slice(0, 4).map((a) => el('p', { class: 'clip' }, [a.text || ''])),
      );
    },
  };

  // ---------------------------------------------------------------------------
  // Browser (Scout): native view managed by main, toolbar here
  // ---------------------------------------------------------------------------
  const Scout = {
    resizeObserver: null,
    quickBuilt: false,

    setup() {
      $('#br-back').addEventListener('click', () => api.browser.back().then(applyBrowserState));
      $('#br-fwd').addEventListener('click', () => api.browser.forward().then(applyBrowserState));
      $('#br-reload').addEventListener('click', () => api.browser.reload());
      $('#br-url-form').addEventListener('submit', (e) => {
        e.preventDefault();
        let url = $('#br-url').value.trim();
        if (!url) return;
        if (!/^https?:\/\//i.test(url)) url = 'https://' + url;
        if (!/^https:\/\//i.test(url)) {
          toast('Only https addresses can be opened', 'error');
          return;
        }
        api.browser.navigate(url).catch((err) => toast(err.message, 'error'));
      });
      $('#br-capture').addEventListener('click', async (e) => {
        await withBusy(e.currentTarget, async () => {
          try {
            const res = await api.browser.capture();
            const added = countOf(res && res.result && res.result.added);
            const found = res ? res.found : 0;
            toast(added === null
              ? `Captured ${found} profile${found === 1 ? '' : 's'} from this page`
              : `Captured ${found}, ${added} new lead${added === 1 ? '' : 's'}`, 'success');
            refreshView('leads');
          } catch (err) {
            toast(err.message || 'Capture failed', 'error');
          }
        });
      });
      $('#br-auto').addEventListener('change', (e) => {
        api.browser.autoScroll(e.currentTarget.checked).then(applyBrowserState).catch((err) => {
          e.currentTarget.checked = false;
          toast(err.message, 'error');
        });
      });
      api.on('browser:state', applyBrowserState);

      const slot = $('#browser-slot');
      this.resizeObserver = new ResizeObserver(() => this.sendBounds());
      this.resizeObserver.observe(slot);
      window.addEventListener('resize', () => this.sendBounds());
    },

    sendBounds() {
      if (currentTab !== 'browser') return;
      const r = $('#browser-slot').getBoundingClientRect();
      api.browser.setBounds({ x: r.left, y: r.top, width: r.width, height: r.height });
    },

    async enter() {
      const r = $('#browser-slot').getBoundingClientRect();
      try {
        const state = await api.browser.show({ x: r.left, y: r.top, width: r.width, height: r.height });
        applyBrowserState(state);
      } catch (err) {
        toast(err.message || 'Browser could not open', 'error');
      }
      if (!this.quickBuilt) await this.buildQuick();
    },

    leave() {
      api.browser.hide().catch(() => {});
      $('#br-auto').checked = false;
    },

    async buildQuick() {
      const settings = await quiet(M.getSettings, {});
      const game = (settings.gameName || '').trim();
      const terms = [...new Set([game, ...keywordList(settings)].filter(Boolean))].slice(0, 8);
      const box = $('#br-quick');
      box.replaceChildren();
      if (!terms.length) {
        box.appendChild(el('span', { class: 'hint', text: 'Add a game name or keywords in Settings to get quick searches.' }));
        return;
      }
      for (const site of SITES) {
        box.appendChild(el('div', { class: 'quick-group' }, [
          el('span', { class: 'label-sm', text: site.label }),
          ...terms.map((term) => el('button', {
            class: 'chip',
            type: 'button',
            text: term,
            title: `${site.label}: ${term}`,
            on: { click: () => api.browser.navigate(site.url(encodeURIComponent(term))).catch((err) => toast(err.message, 'error')) },
          })),
        ]));
      }
      this.quickBuilt = true;
    },
  };

  function setBrowserStatus(text, kind) {
    const s = $('#br-status');
    s.textContent = text;
    s.dataset.kind = kind || 'info';
  }

  function applyBrowserState(state) {
    if (!state) return;
    $('#br-back').disabled = !state.canGoBack;
    $('#br-fwd').disabled = !state.canGoForward;
    const urlInput = $('#br-url');
    if (document.activeElement !== urlInput) urlInput.value = state.url || '';
    $('#br-auto').checked = Boolean(state.autoScrolling);
    $('#br-reload').classList.toggle('is-busy', Boolean(state.loading));
    if (currentTab === 'browser') {
      let text = state.title || state.url || 'Idle';
      if (state.autoScrolling) text = `Auto-scrolling: ${state.scrolls} of 30 scrolls`;
      else if (state.lastCapture && state.lastCapture.error) text = 'Capture failed: ' + state.lastCapture.error;
      setBrowserStatus(text, state.lastCapture && state.lastCapture.error ? 'error' : 'info');
    }
  }

  // ---------------------------------------------------------------------------
  // Leads
  // ---------------------------------------------------------------------------
  let leadFilter = 'all';
  const Leads = {
    rows: [],

    setup() {
      $$('#lead-filter .seg-btn').forEach((b) => b.addEventListener('click', () => {
        leadFilter = b.dataset.platform;
        $$('#lead-filter .seg-btn').forEach((x) => x.classList.toggle('is-active', x === b));
        this.render();
      }));

      $('#yt-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        const f = e.currentTarget;
        const submit = $('button[type=submit]', f);
        await withBusy(submit, async () => {
          const opts = {
            keywords: f.keywords.value.split(',').map((k) => k.trim()).filter(Boolean),
            minSubscribers: Number(f.minSubs.value) || 0,
            maxSubscribers: Number(f.maxSubs.value) || 0,
          };
          const res = await call(M.ytSearch, opts);
          const n = countOf(res && res.added !== undefined ? res.added : res) || 0;
          toast(`YouTube search found ${n} channel${n === 1 ? '' : 's'}`, 'success');
          this.refresh();
        }).catch(() => {});
      });

      $('#tt-import').addEventListener('click', (e) => this.importText(e.currentTarget, 'tiktok', $('#tt-text'), M.ttImport));
      $('#dc-import').addEventListener('click', (e) => this.importText(e.currentTarget, 'discord', $('#dc-text'), M.dcImport));

      $('#lead-rows').addEventListener('click', (e) => {
        const btn = e.target.closest('[data-draft]');
        if (btn) this.generate(btn, btn.dataset.draft);
      });
    },

    async importText(button, platform, field, method) {
      const text = field.value.trim();
      if (!text) {
        toast('Paste at least one profile or invite first', 'error');
        return;
      }
      await withBusy(button, async () => {
        const res = await call(method, text);
        const added = countOf(res && res.added);
        toast(added === null ? 'Import finished' : `Imported ${added} ${platform} lead${added === 1 ? '' : 's'}`, 'success');
        field.value = '';
        this.refresh();
      }).catch(() => {});
    },

    async generate(button, leadId) {
      await withBusy(button, async () => {
        await call(M.generateDraft, leadId);
        toast('Draft created. Review it in Drafts.', 'success');
        this.refresh();
      }).catch(() => {});
    },

    async refresh() {
      this.rows = await quiet(M.listLeads, []);
      this.render();
      const quickHint = $('#lead-empty');
      quickHint.hidden = this.rows.length > 0;
    },

    render() {
      const visible = this.rows
        .filter((r) => leadFilter === 'all' || r.platform === leadFilter)
        .sort((a, b) => (Number(b.score) || 0) - (Number(a.score) || 0));
      $('#lead-count').textContent = String(visible.length);
      const tbody = $('#lead-rows');
      tbody.replaceChildren(...visible.map((lead) => el('tr', null, [
        el('td', { class: 'num' }, [el('span', { class: 'score mono', text: String(Math.round(Number(lead.score) || 0)) })]),
        el('td', null, [el('span', { class: 'pill pill-' + lead.platform, text: lead.platform })]),
        el('td', null, [
          el('div', { class: 'lead-name', text: lead.name || lead.handle || '(unnamed)' }),
          lead.url ? el('a', { class: 'lead-link', href: lead.url, text: lead.url, on: { click: (e) => { e.preventDefault(); api.openExternal(lead.url).catch((err) => toast(err.message, 'error')); } } }) : null,
        ]),
        el('td', { class: 'num mono', text: fmtNum(lead.followers ?? lead.subscribers) }),
        el('td', null, [el('span', { class: 'status', text: lead.status || 'new' })]),
        el('td', { class: 'actions-col' }, [
          el('button', { class: 'btn small', type: 'button', 'data-draft': lead.id, text: 'Generate draft' }),
        ]),
      ])));
      $('#lead-empty').hidden = this.rows.length > 0;
    },
  };

  // ---------------------------------------------------------------------------
  // Drafts
  // ---------------------------------------------------------------------------
  let draftFilter = 'all';
  const Drafts = {
    rows: [],
    leads: new Map(),

    setup() {
      $('#draft-filter').addEventListener('change', (e) => {
        draftFilter = e.currentTarget.value;
        this.render();
      });
      $('#draft-list').addEventListener('click', (e) => this.onAction(e));
    },

    async refresh() {
      const [drafts, leads] = await Promise.all([quiet(M.listDrafts, []), quiet(M.listLeads, [])]);
      this.rows = drafts;
      this.leads = new Map(leads.map((l) => [l.id, l]));
      this.render();
    },

    render() {
      const list = $('#draft-list');
      const visible = this.rows.filter((d) => draftFilter === 'all' || d.status === draftFilter);
      $('#draft-empty').hidden = visible.length > 0;
      list.replaceChildren(...visible.map((d) => this.card(d)));
    },

    card(d) {
      const lead = this.leads.get(d.leadId) || {};
      const textarea = el('textarea', { class: 'textarea draft-text', rows: 5, 'data-field': 'text', value: d.body || '' });
      textarea.value = d.body || '';
      return el('article', { class: 'panel draft', dataset: { id: d.id } }, [
        el('div', { class: 'panel-head' }, [
          el('div', null, [
            el('span', { class: 'pill pill-' + (lead.platform || d.platform || 'youtube'), text: lead.platform || d.platform || 'lead' }),
            el('h3', { class: 'draft-title', text: lead.name || lead.handle || 'Lead ' + (d.leadId || '') }),
          ]),
          el('span', { class: 'status status-' + d.status, text: d.status }),
        ]),
        textarea,
        el('div', { class: 'row-gap wrap' }, [
          el('button', { class: 'btn ghost small', type: 'button', 'data-action': 'save', text: 'Save edit' }),
          d.status === 'draft' ? el('button', { class: 'btn primary small', type: 'button', 'data-action': 'approve', text: 'Approve' }) : null,
          el('button', { class: 'btn primary small', type: 'button', 'data-action': 'copy-open', text: 'Copy & open profile', disabled: !(lead.url || lead.profileUrl) }),
          el('button', { class: 'btn ghost small', type: 'button', 'data-action': 'sent', text: 'Mark sent', disabled: d.status === 'sent' || d.status === 'replied' }),
          el('button', { class: 'btn ghost small', type: 'button', 'data-action': 'replied', text: 'Mark replied', disabled: d.status !== 'sent' && d.status !== 'replied' }),
        ]),
      ]);
    },

    async onAction(e) {
      const btn = e.target.closest('button[data-action]');
      if (!btn) return;
      const card = btn.closest('.draft');
      const id = card.dataset.id;
      const draft = this.rows.find((d) => String(d.id) === String(id));
      if (!draft) return;
      const lead = this.leads.get(draft.leadId) || {};
      const text = $('.draft-text', card).value;
      const action = btn.dataset.action;

      await withBusy(btn, async () => {
        if (action === 'save') {
          await call(M.updateDraft, id, { body: text });
          toast('Draft saved', 'success');
        } else if (action === 'approve') {
          await call(M.updateDraft, id, { body: text });
          await call(M.setDraftStatus, id, 'approved');
          toast('Approved. You can copy it now.', 'success');
        } else if (action === 'copy-open') {
          const ok = await copyText(text);
          const url = lead.url || lead.profileUrl;
          if (url) await api.openExternal(url);
          toast(ok ? 'Copied. Paste it in the profile yourself, then mark it sent.' : 'Could not copy. Select the text and copy it.', ok ? 'success' : 'error');
        } else if (action === 'sent') {
          await call(M.setDraftStatus, id, 'sent');
          toast('Marked as sent', 'success');
        } else if (action === 'replied') {
          await call(M.setDraftStatus, id, 'replied');
          toast('Marked as replied', 'success');
        }
      }).catch(() => {});
      this.refresh();
    },
  };

  // ---------------------------------------------------------------------------
  // Announcements
  // ---------------------------------------------------------------------------
  let announceState = 'pending';
  const Announcements = {
    rows: [],

    setup() {
      $$('#announce-filter .seg-btn').forEach((b) => b.addEventListener('click', () => {
        announceState = b.dataset.state;
        $$('#announce-filter .seg-btn').forEach((x) => x.classList.toggle('is-active', x === b));
        this.render();
      }));
      $('#announce-list').addEventListener('click', (e) => this.onAction(e));
      $('#compose-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        const f = e.currentTarget;
        const text = f.text.value.trim();
        if (!text) return;
        await withBusy($('button[type=submit]', f), async () => {
          await call(M.addCompose, text, 'manual');
          f.text.value = '';
          toast('Added to pending', 'success');
          this.refresh();
        }).catch(() => {});
      });
      $('#listen-start').addEventListener('click', (e) => this.toggleListeners(e.currentTarget, true));
      $('#listen-stop').addEventListener('click', (e) => this.toggleListeners(e.currentTarget, false));
    },

    async toggleListeners(button, on) {
      await withBusy(button, async () => {
        await call(on ? M.triggersStart : M.triggersStop);
        toast(on ? 'Listeners started' : 'Listeners stopped', 'success');
      }).catch(() => {});
      this.refreshListeners();
    },

    async refreshListeners() {
      const status = await quiet(M.triggersStatus, null) || {};
      const running = Boolean(status.running);
      const badge = $('#listener-badge');
      badge.dataset.state = running ? 'running' : 'stopped';
      $('.badge-text', badge).textContent = running ? 'Running' : 'Stopped';
      const rows = [
        ['Telegram', status.telegramConfigured ? 'configured' : 'not set'],
        ['Email', status.emailConfigured ? 'configured' : 'not set'],
      ];
      $('#listener-status').replaceChildren(...rows.flatMap(([k, v]) => [el('dt', { text: k }), el('dd', { text: v })]));
    },

    async refresh() {
      this.rows = await quiet(M.listAnnouncements, []);
      this.render();
      this.refreshListeners();
    },

    render() {
      const list = $('#announce-list');
      const visible = this.rows.filter((a) => a.status === announceState);
      if (!visible.length) {
        list.replaceChildren(el('div', { class: 'empty', text: announceState === 'pending' ? 'Nothing pending.' : 'Nothing published yet.' }));
        return;
      }
      list.replaceChildren(...visible.map((a) => el('article', { class: 'panel announce', dataset: { id: a.id } }, [
        el('div', { class: 'panel-head' }, [
          el('span', { class: 'label-sm', text: (a.source || 'manual') + ' - ' + fmtTime(a.createdAt) }),
          el('span', { class: 'status status-' + a.status, text: a.status }),
        ]),
        el('textarea', { class: 'textarea announce-text', rows: 4, 'data-field': 'text' }),
        el('div', { class: 'row-gap wrap' }, [
          el('button', { class: 'btn ghost small', type: 'button', 'data-action': 'save', text: 'Save edit' }),
          a.status === 'pending' ? el('button', { class: 'btn primary small', type: 'button', 'data-action': 'publish', text: 'Publish' }) : null,
        ]),
      ])));
      // Set textarea values through the property (no HTML parsing of user text).
      $$('.announce', list).forEach((card, i) => {
        const a = visible[i];
        $('.announce-text', card).value = a.text || '';
      });
    },

    async onAction(e) {
      const btn = e.target.closest('button[data-action]');
      if (!btn) return;
      const card = btn.closest('.announce');
      const id = card.dataset.id;
      const text = $('.announce-text', card).value;
      await withBusy(btn, async () => {
        if (btn.dataset.action === 'save') {
          await call(M.updateAnnouncement, id, text);
          toast('Saved', 'success');
        } else {
          await call(M.updateAnnouncement, id, text);
          await call(M.publishAnnouncement, id);
          toast('Published', 'success');
        }
      }).catch(() => {});
      this.refresh();
    },
  };

  // ---------------------------------------------------------------------------
  // Settings
  // ---------------------------------------------------------------------------
  // Short text for the voice model state (core.voice.status() shape: {ready, model, downloading, progress, error}).
  function voiceLine(v, model) {
    if (!v || v.available === false) return `Not available${v && v.reason ? ' (' + v.reason + ')' : ''}`;
    if (v.error) return `Error: ${v.error}`;
    if (v.downloading) return `Downloading ${model || v.model || 'model'} ${Math.round(Number(v.progress) || 0)}%`;
    if (v.ready) return `Ready (${v.model || model || 'model'})`;
    return `Not loaded yet (${v.model || model || 'model'})`;
  }

  let settingsCache = {};
  const Settings = {
    setup() {
      $('#settings-save').addEventListener('click', (e) => this.save(e.currentTarget));
      $('#settings-reload').addEventListener('click', () => this.refresh());
      $$('[data-test]').forEach((b) => b.addEventListener('click', () => this.test(b)));
      $('#remote-start').addEventListener('click', (e) => this.remote(e.currentTarget, M.remoteStart));
      $('#remote-stop').addEventListener('click', (e) => this.remote(e.currentTarget, M.remoteStop));
    },

    async remote(button, method) {
      await withBusy(button, async () => {
        await call(method);
        toast(method === M.remoteStart ? 'Remote agent started' : 'Remote agent stopped', 'success');
      }).catch(() => {});
      await quiet(M.getSettings, {}).then((s) => { settingsCache = s; });
      // Keep the checkbox in step with the saved flag, without discarding other unsaved edits.
      const box = $('#settings-form [name=remoteAgentEnabled]');
      if (box) box.checked = Boolean(settingsCache.remoteAgentEnabled);
      this.refreshRemote();
    },

    build(settings) {
      const form = $('#settings-form');
      form.replaceChildren(...SETTINGS_SCHEMA.map((group) => el('article', { class: 'panel' }, [
        el('h2', { class: 'panel-title', text: group.group }),
        ...group.fields.map((f) => this.field(f, getPath(settings, f.key))),
      ])));
    },

    field(f, value) {
      const id = 'set-' + f.key.replace(/\./g, '-');
      if (f.type === 'bool') {
        return el('label', { class: 'toggle', for: id }, [
          el('input', { id, name: f.key, type: 'checkbox', checked: Boolean(value), 'data-type': 'bool' }),
          el('span', { text: f.label }),
        ]);
      }
      const inputType = f.type === 'secret' ? 'password' : f.type === 'number' ? 'number' : 'text';
      const input = el('input', {
        id, name: f.key, type: inputType, placeholder: f.placeholder || '',
        autocomplete: f.type === 'secret' ? 'new-password' : 'off',
        'data-type': f.type,
      });
      input.value = f.type === 'list' ? (Array.isArray(value) ? value.join(', ') : (value || '')) : (value ?? '');
      return el('label', { class: 'field', for: id }, [el('span', { text: f.label }), input]);
    },

    collect() {
      const patch = {};
      for (const input of $$('#settings-form [name]')) {
        const key = input.name;
        const type = input.dataset.type;
        let value;
        if (type === 'bool') value = input.checked;
        else if (type === 'number') value = input.value === '' ? null : Number(input.value);
        else if (type === 'list') value = input.value.split(',').map((s) => s.trim()).filter(Boolean);
        else value = input.value.trim();
        setPath(patch, key, value);
      }
      return patch;
    },

    async refresh() {
      settingsCache = await quiet(M.getSettings, {});
      this.build(settingsCache);
      this.refreshRemote();
    },

    // Shows listener state from core.remote.status(). Voice fields come from core.voice.status().
    async refreshRemote() {
      const st = await quiet(M.remoteStatus, null);
      const rows = [];
      if (!st) {
        rows.push(['Status', 'Not available']);
      } else {
        const tg = st.telegram || {};
        const dc = st.discord || {};
        const v = st.voice || {};
        rows.push(['Remote agent', st.listening ? 'Listening' : 'Stopped']);
        rows.push(['Telegram', tg.configured ? (tg.polling ? 'Polling' : 'Configured, not polling') : 'Not set']);
        rows.push(['Discord', dc.configured
          ? (dc.online ? `Online${dc.username ? ' as ' + dc.username : ''}` : `Offline${dc.lastError ? ' (' + dc.lastError + ')' : ''}`)
          : 'Not set']);
        rows.push(['Voice', voiceLine(v, st.whisperModel)]);
      }
      $('#remote-status').replaceChildren(...rows.flatMap(([k, val]) => [el('dt', { text: k }), el('dd', { text: val })]));
    },

    async save(button) {
      await withBusy(button, async () => {
        const patch = this.collect();
        await call(M.saveSettings, patch);
        settingsCache = await quiet(M.getSettings, settingsCache);
        toast('Settings saved', 'success');
        checkOllama();
      }).catch(() => {});
    },

    async test(button) {
      const map = { ollama: M.testOllama, discord: M.testDiscord, telegram: M.testTelegram };
      const out = $('#test-out');
      await withBusy(button, async () => {
        try {
          const res = await api.call(map[button.dataset.test]);
          out.hidden = false;
          out.textContent = `${button.textContent}: ${typeof res === 'string' ? res : JSON.stringify(res, null, 2)}`;
          out.dataset.kind = 'ok';
        } catch (err) {
          out.hidden = false;
          out.textContent = `${button.textContent}: failed - ${err.message}`;
          out.dataset.kind = 'error';
        }
      });
    },
  };

  // ---------------------------------------------------------------------------
  // Logs
  // ---------------------------------------------------------------------------
  const LEVELS = { debug: 10, info: 20, warn: 30, error: 40 };
  let logTimer = null;
  const Logs = {
    setup() {
      $('#log-level').addEventListener('change', () => this.refresh());
      $('#log-auto').addEventListener('change', () => this.schedule());
      $('[data-action=refresh-logs]').addEventListener('click', () => this.refresh());
    },

    schedule() {
      if (logTimer) clearInterval(logTimer);
      logTimer = null;
      if ($('#log-auto').checked) logTimer = setInterval(() => {
        if (currentTab === 'logs') this.refresh();
      }, 3000);
    },

    async refresh() {
      const min = LEVELS[$('#log-level').value] || 20;
      const entries = await quiet(M.recentLogs, [], 300);
      const list = $('#log-list');
      const shown = entries
        .filter((e) => (LEVELS[e.level] || 20) >= min)
        .slice(-300);
      list.replaceChildren(...(shown.length ? shown : [el('div', { class: 'empty', text: 'No entries at this level.' })]).map((e) => (
        e.nodeType ? e : el('div', { class: 'log-row level-' + (e.level || 'info') }, [
          el('span', { class: 'mono log-time', text: fmtTime(e.ts || e.time) }),
          el('span', { class: 'log-level', text: (e.level || 'info').toUpperCase() }),
          el('span', { class: 'log-scope', text: e.module || e.scope || '' }),
          el('span', { class: 'log-msg', text: e.message || e.msg || JSON.stringify(e) }),
        ])
      )));
      list.scrollTop = list.scrollHeight;
    },
  };

  // ---------------------------------------------------------------------------
  // Dashboard view registration
  // ---------------------------------------------------------------------------
  const VIEWS = {
    chat: { refresh: () => MM.chat && MM.chat.refresh() },
    dashboard: { refresh: () => Dashboard.refresh() },
    leads: { refresh: () => Leads.refresh() },
    browser: { refresh: () => {} },
    drafts: { refresh: () => Drafts.refresh() },
    announcements: { refresh: () => Announcements.refresh() },
    skills: { refresh: () => MM.skills && MM.skills.refresh() },
    video: { refresh: () => MM.video && MM.video.refresh() },
    editor: { refresh: () => MM.editor && MM.editor.refresh() },
    settings: { refresh: () => Settings.refresh() },
    logs: { refresh: () => Logs.refresh() },
  };

  function bootUpdates() {
    api.on('update:status', (s) => {
      const labels = {
        checking: 'Checking for updates',
        available: `Update ${s.version || ''} found, downloading`,
        downloading: `Downloading update ${s.percent || 0}%`,
        downloaded: `Update ${s.version || ''} ready, installs on quit`,
        none: 'Up to date',
        error: 'Update check failed',
      };
      setUpdateLine(labels[s.state] || 'Updates: idle');
    });
  }

  function boot() {
    setupWindowControls();
    setupTabs();
    Leads.setup();
    Drafts.setup();
    Announcements.setup();
    Settings.setup();
    Logs.setup();
    Scout.setup();
    bootUpdates();

    $('[data-action=refresh-dashboard]').addEventListener('click', () => Dashboard.refresh());
    $('#tt-hashtags').replaceChildren();
    $('#tt-text').addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) $('#tt-import').click(); });

    // TikTok hashtag search links come from core (leads.tiktok.searchUrls).
    quiet(M.ttSearchUrls, []).then((links) => {
      const list = Array.isArray(links) ? links.slice(0, 12) : [];
      $('#tt-hashtags').replaceChildren(...list.map((link) => {
        const url = typeof link === 'string' ? link : link.url;
        const label = typeof link === 'string' ? link : (link.keyword || link.tag || link.label || url);
        return el('button', {
          class: 'chip', type: 'button', text: label, title: url,
          on: { click: () => api.openExternal(url).catch((err) => toast(err.message, 'error')) },
        });
      }));
      if (!list.length) $('#tt-hashtags').appendChild(el('span', { class: 'hint', text: 'Hashtag links appear once keywords are set.' }));
    });

    // chat.js and skills.js register their setup here (they load after this file).
    MM.onBoot.forEach((fn) => fn());

    showTab('chat');
    checkOllama();
    Logs.schedule();
    setInterval(checkOllama, 60000);
  }

  // Shared helpers for chat.js and skills.js.
  const MM = window.MM = {
    api, M, el, $, $$, call, quiet, toast, withBusy, copyText, keywordList,
    fmtTime, showTab, refreshView, setBrowserStatus,
    onBoot: [],
    views: VIEWS,
    chat: null,
    skills: null,
    get tab() { return currentTab; },
  };

  document.addEventListener('DOMContentLoaded', boot);
})();
