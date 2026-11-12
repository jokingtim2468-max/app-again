/* Chat: conversation list, message column, streaming replies, tool cards,
 * skill chips and composer. Depends on app.js (window.MM) and markdown.js. */
(function () {
  'use strict';

  const MM = window.MM;
  const { api, M, el, $, call, quiet, toast, withBusy, copyText } = MM;
  const md = window.Markdown;
  const SKILL_KEY = 'mm.selectedSkills';
  const GROUPS = ['Today', 'Yesterday', 'Previous 7 days', 'Older'];
  const DAY = 86400000;

  const S = {
    convs: [],
    activeId: null,
    skills: [],
    selected: loadSelected(),
    run: null,
    emptyNode: null,
    searchTimer: null,
    attachment: null, // {path, name}: a video picked with the paperclip, sent with the next message
  };

  function loadSelected() {
    try {
      return new Set(JSON.parse(localStorage.getItem(SKILL_KEY) || '[]'));
    } catch (_) {
      return new Set();
    }
  }

  function saveSelected() {
    try {
      localStorage.setItem(SKILL_KEY, JSON.stringify([...S.selected]));
    } catch (_) {
      // Storage can be unavailable; the selection then lasts for this session only.
    }
  }

  const col = () => $('#chat-col');
  const scroller = () => $('#chat-scroll');
  const input = () => $('#composer-input');

  function scrollToEnd(force) {
    const sc = scroller();
    const nearBottom = sc.scrollHeight - sc.scrollTop - sc.clientHeight < 140;
    if (force || nearBottom) sc.scrollTop = sc.scrollHeight;
  }

  // ---------------------------------------------------------------------------
  // Conversation list
  // ---------------------------------------------------------------------------
  function bucketOf(c) {
    const t = new Date(c.updatedAt || c.createdAt || 0).getTime() || 0;
    const now = new Date();
    const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    if (t >= startToday) return 'Today';
    if (t >= startToday - DAY) return 'Yesterday';
    if (t >= startToday - 7 * DAY) return 'Previous 7 days';
    return 'Older';
  }

  function renderList() {
    const groups = new Map(GROUPS.map((g) => [g, []]));
    for (const c of S.convs) groups.get(bucketOf(c)).push(c);
    const nodes = [];
    for (const [label, items] of groups) {
      if (!items.length) continue;
      nodes.push(el('div', { class: 'conv-group-label', text: label }));
      items.forEach((c) => nodes.push(convItem(c)));
    }
    const searching = $('#conv-search').value.trim();
    $('#conv-list').replaceChildren(...(nodes.length
      ? nodes
      : [el('div', { class: 'conv-empty', text: searching ? 'No matching chats' : 'No chats yet. Start one below.' })]));
  }

  function convItem(c) {
    const active = c.id === S.activeId;
    return el('div', {
      class: 'conv-item' + (active ? ' is-active' : ''),
      'data-id': c.id,
      role: 'button',
      tabindex: '0',
      'aria-current': active ? 'true' : undefined,
    }, [
      el('span', { class: 'conv-title', text: c.title || 'Untitled chat' }),
      el('span', { class: 'conv-acts' }, [
        el('button', { class: 'conv-act', type: 'button', 'data-act': 'rename', title: 'Rename', 'aria-label': 'Rename chat', text: 'Rename' }),
        el('button', { class: 'conv-act conv-del', type: 'button', 'data-act': 'delete', title: 'Delete', 'aria-label': 'Delete chat', text: '×' }),
      ]),
    ]);
  }

  async function refreshList() {
    const q = $('#conv-search').value.trim();
    const rows = q ? await quiet(M.convSearch, [], q) : await quiet(M.convList, []);
    S.convs = Array.isArray(rows) ? rows : [];
    renderList();
  }

  function onListClick(e) {
    const item = e.target.closest('.conv-item');
    if (!item || item.querySelector('input')) return;
    const id = item.dataset.id;
    const act = e.target.closest('[data-act]');
    if (act) {
      e.stopPropagation();
      if (act.dataset.act === 'rename') startRename(item, id);
      else armDelete(act, id);
      return;
    }
    openConv(id);
  }

  function startRename(item, id) {
    const current = S.convs.find((c) => c.id === id);
    const field = el('input', { class: 'input conv-rename', type: 'text', maxlength: '80', value: current ? current.title || '' : '', 'aria-label': 'Chat title' });
    const title = item.querySelector('.conv-title');
    title.replaceWith(field);
    field.focus();
    field.select();
    let done = false;
    const finish = async (save) => {
      if (done) return;
      done = true;
      const next = field.value.trim();
      if (save && next && current && next !== current.title) {
        try {
          await call(M.convRename, id, next);
          if (id === S.activeId) $('#chat-title').textContent = next;
        } catch (_) {
          // call() already showed the error.
        }
      }
      refreshList();
    };
    field.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); finish(true); }
      if (e.key === 'Escape') { e.preventDefault(); finish(false); }
    });
    field.addEventListener('blur', () => finish(true));
    field.addEventListener('click', (e) => e.stopPropagation());
  }

  function armDelete(btn, id) {
    if (btn.dataset.armed) {
      removeConv(id);
      return;
    }
    btn.dataset.armed = '1';
    btn.textContent = 'Delete?';
    btn.classList.add('is-armed');
    setTimeout(() => {
      if (!btn.isConnected) return;
      delete btn.dataset.armed;
      btn.textContent = '×';
      btn.classList.remove('is-armed');
    }, 3000);
  }

  async function removeConv(id) {
    try {
      await call(M.convRemove, id);
      if (id === S.activeId) newChat();
      toast('Chat deleted', 'success');
    } catch (_) {
      // call() already showed the error.
    }
    refreshList();
  }

  // ---------------------------------------------------------------------------
  // Opening, header, empty state
  // ---------------------------------------------------------------------------
  function setHeader(title) {
    $('#chat-title').textContent = title || 'New chat';
    const n = S.selected.size;
    $('#chat-meta').textContent = n ? `${n} skill${n === 1 ? '' : 's'} on` : '';
  }

  function showEmpty() {
    if (!S.emptyNode) S.emptyNode = $('#empty-chat');
    col().replaceChildren(S.emptyNode);
  }

  function newChat() {
    if (S.run) return;
    S.activeId = null;
    setHeader(null);
    showEmpty();
    renderList();
    input().focus();
  }

  async function openConv(id) {
    if (S.run) {
      toast('Stop the current reply first', 'info');
      return;
    }
    const conv = await call(M.convGet, id);
    if (!conv) return;
    S.activeId = id;
    setHeader(conv.title || 'Untitled chat');
    const msgs = conv.messages || conv.history || [];
    if (!msgs.length) showEmpty();
    else col().replaceChildren(...msgs.map(renderMessage));
    renderList();
    scrollToEnd(true);
  }

  // ---------------------------------------------------------------------------
  // Messages and tool cards
  // ---------------------------------------------------------------------------
  function userNode(text) {
    return el('div', { class: 'msg user' }, [el('div', { class: 'bubble', text })]);
  }

  function renderMessage(m) {
    if (m.role === 'user') return userNode(m.content || '');
    const node = el('div', { class: 'msg assistant' });
    for (const t of m.tools || m.toolCalls || []) node.appendChild(toolCard(normalizeTool(t)));
    const body = el('div', { class: 'md' });
    body.innerHTML = md.render(m.content || '');
    node.appendChild(body);
    return node;
  }

  function normalizeTool(t) {
    return {
      id: t.id,
      name: t.name,
      title: t.title || t.summary || t.name || 'Tool',
      status: t.status || (t.result !== undefined ? 'done' : 'running'),
      result: t.result,
    };
  }

  function resultTitle(evt) {
    const drafts = extractDrafts(evt.result);
    if (drafts.length) return `Drafted ${drafts.length} message${drafts.length === 1 ? '' : 's'}`;
    return evt.summary || evt.name ? String(evt.summary || evt.name).replace(/_/g, ' ') : 'Tool result';
  }

  function stateLabel(status) {
    return status === 'running' ? 'Working' : status === 'error' ? 'Failed' : 'Done';
  }

  function toolCard(t) {
    const card = el('article', { class: 'tool-card', 'data-state': t.status });
    const title = el('span', { class: 'tool-title', text: t.title });
    const state = el('span', { class: 'tool-state', text: stateLabel(t.status) });
    const head = el('button', { class: 'tool-head', type: 'button', 'aria-expanded': 'false' }, [
      el('span', { class: 'tool-dot', 'aria-hidden': 'true' }),
      title,
      state,
      el('span', { class: 'tool-chev', 'aria-hidden': 'true', text: '›' }),
    ]);
    const body = el('div', { class: 'tool-body', hidden: true });
    card._parts = { title, state, body, head, tool: t };
    head.addEventListener('click', () => {
      const open = body.hidden;
      body.hidden = !open;
      head.setAttribute('aria-expanded', String(open));
      card.classList.toggle('is-open', open);
      if (open) fillToolBody(card);
    });
    card.append(head, body);
    return card;
  }

  function updateToolCard(card, t) {
    const p = card._parts;
    p.tool = { ...p.tool, ...t };
    p.title.textContent = p.tool.title;
    p.state.textContent = stateLabel(p.tool.status);
    card.dataset.state = p.tool.status;
    if (p.body.dataset.filled) {
      p.body.dataset.filled = '';
      p.body.replaceChildren();
      if (!p.body.hidden) fillToolBody(card);
    }
  }

  function extractDrafts(result) {
    if (!result) return [];
    if (Array.isArray(result)) return result.filter((x) => x && typeof x === 'object');
    if (result && Array.isArray(result.drafts)) return result.drafts.filter((x) => x && typeof x === 'object');
    return [];
  }

  async function fillToolBody(card) {
    const p = card._parts;
    if (p.body.dataset.filled) return;
    p.body.dataset.filled = '1';
    const t = p.tool;
    if (t.status === 'running' && t.result === undefined) {
      p.body.appendChild(el('p', { class: 'hint', text: 'Working on it...' }));
      return;
    }
    const drafts = extractDrafts(t.result);
    if (drafts.length) {
      const leads = await quiet(M.listLeads, []);
      const byId = new Map(leads.map((l) => [l.id, l]));
      p.body.replaceChildren(...drafts.map((d) => draftItem(d, byId.get(d.leadId))));
      return;
    }
    const text = typeof t.result === 'string' ? t.result : JSON.stringify(t.result ?? {}, null, 2);
    p.body.appendChild(el('pre', { class: 'tool-raw', text }));
  }

  function draftItem(d, lead) {
    const url = d.url || d.profileUrl || (lead && lead.url) || '';
    const status = d.status || 'draft';
    const sent = el('button', {
      class: 'btn ghost small', type: 'button',
      text: status === 'sent' || status === 'replied' ? 'Sent' : 'Mark sent',
      disabled: !d.id || status === 'sent' || status === 'replied',
    });
    const text = d.body || d.text || '';
    const copy = el('button', { class: 'btn primary small', type: 'button', text: 'Copy & open profile', disabled: !text });
    copy.addEventListener('click', async () => {
      const ok = await copyText(text);
      if (url) {
        try {
          await api.openExternal(url);
        } catch (err) {
          toast(err.message, 'error');
        }
      }
      toast(ok ? 'Copied. Paste it yourself, then mark it sent.' : 'Could not copy. Select the text and copy it.', ok ? 'success' : 'error');
    });
    sent.addEventListener('click', () => withBusy(sent, async () => {
      await call(M.setDraftStatus, d.id, 'sent');
      sent.textContent = 'Sent';
      sent.disabled = true;
      toast('Marked as sent', 'success');
    }).catch(() => {}));
    return el('div', { class: 'draft-item' }, [
      el('div', { class: 'draft-head' }, [
        el('span', { class: 'lead-name', text: d.name || d.handle || (lead && lead.name) || (lead && lead.handle) || 'Lead' }),
        el('span', { class: 'status status-' + status, text: status }),
      ]),
      el('pre', { class: 'draft-text', text }),
      el('div', { class: 'row-gap wrap' }, [copy, sent]),
    ]);
  }

  // ---------------------------------------------------------------------------
  // Streaming
  // ---------------------------------------------------------------------------
  function newRunId() {
    if (window.crypto && typeof window.crypto.randomUUID === 'function') return window.crypto.randomUUID();
    return 'r' + Date.now().toString(36) + Math.random().toString(36).slice(2);
  }

  // attachment (optional): {path, name} of a video. It is sent as context: "[attached video: name]".
  async function send(raw, attachment) {
    const typed = String(raw || '').trim();
    if (!typed || S.run) return false;
    const att = attachment && attachment.path ? { path: String(attachment.path), name: String(attachment.name || '') } : null;
    const text = att ? `${typed}\n[attached video: ${att.name}]` : typed;

    if (!S.activeId) {
      const created = await call(M.convCreate, { title: text.slice(0, 60) });
      if (!created) return false;
      const conv = typeof created === 'object' ? created : { id: created };
      S.activeId = conv.id;
      setHeader(conv.title || text.slice(0, 60));
      col().replaceChildren();
      refreshList();
    }

    col().appendChild(userNode(text));
    const body = el('div', { class: 'md' });
    const typing = el('div', { class: 'typing', 'aria-label': 'Thinking' }, [el('span'), el('span'), el('span')]);
    const node = el('div', { class: 'msg assistant is-streaming' }, [typing, body]);
    col().appendChild(node);
    scrollToEnd(true);

    const reqId = newRunId();
    const run = { reqId, node, body, typing, seg: body, segText: '', text: '', raf: null, cards: [], off: null };
    S.run = run;
    setSending(true);
    run.off = api.agent.onEvent(reqId, (evt) => onEvent(run, evt));
    api.agent.stream({ convId: S.activeId, text, skills: [...S.selected], reqId, attachment: att });
    return true;
  }

  function clearTyping(run) {
    if (run.typing) {
      run.typing.remove();
      run.typing = null;
    }
  }

  function scheduleRender(run) {
    if (run.raf) return;
    run.raf = requestAnimationFrame(() => {
      run.raf = null;
      run.seg.innerHTML = md.render(run.segText);
      scrollToEnd(false);
    });
  }

  function startSegment(run) {
    run.segText = '';
    run.seg = el('div', { class: 'md' });
    run.node.appendChild(run.seg);
  }

  function onEvent(run, evt) {
    if (S.run !== run || !evt) return;
    switch (evt.type) {
      case 'token': {
        const piece = evt.text ?? evt.token ?? evt.delta ?? '';
        if (!piece) return;
        clearTyping(run);
        run.segText += piece;
        run.text += piece;
        scheduleRender(run);
        break;
      }
      case 'tool_call': {
        clearTyping(run);
        const tool = normalizeTool({ id: evt.id, name: evt.name, title: (evt.name || 'Working').replace(/_/g, ' '), status: 'running' });
        const card = toolCard(tool);
        run.node.appendChild(card);
        run.cards.push(card);
        startSegment(run);
        scrollToEnd(false);
        break;
      }
      case 'tool_result': {
        const card = [...run.cards].reverse().find((c) => (evt.id ? c._parts.tool.id === evt.id : c._parts.tool.status === 'running'));
        const patch = { title: resultTitle(evt), status: evt.error ? 'error' : 'done', result: evt.result };
        if (card) {
          updateToolCard(card, patch);
        } else {
          // No matching call (e.g. offline drafting): show the result on its own.
          const made = toolCard(normalizeTool({ id: evt.id, name: evt.name, title: resultTitle(evt), status: patch.status, result: evt.result }));
          run.node.insertBefore(made, run.seg);
          run.cards.push(made);
        }
        break;
      }
      case 'done': {
        const finalText = evt.message && evt.message.content;
        if (finalText && !run.text) {
          run.segText = finalText;
          run.text = finalText;
        }
        finish(run, evt.aborted ? 'Stopped' : null);
        break;
      }
      case 'error': {
        clearTyping(run);
        run.node.appendChild(el('div', { class: 'msg-error', text: evt.message || evt.error || 'Something went wrong' }));
        finish(run, null);
        break;
      }
      default:
        break;
    }
  }

  function finish(run, note) {
    if (S.run !== run) return;
    if (run.raf) cancelAnimationFrame(run.raf);
    run.raf = null;
    run.seg.innerHTML = md.render(run.segText);
    clearTyping(run);
    if (note) run.node.appendChild(el('div', { class: 'msg-note', text: note }));
    run.node.classList.remove('is-streaming');
    if (run.off) run.off();
    S.run = null;
    setSending(false);
    refreshList();
  }

  function stopRun() {
    const run = S.run;
    if (!run) return;
    api.agent.abort(run.reqId);
    finish(run, 'Stopped');
  }

  // ---------------------------------------------------------------------------
  // Composer
  // ---------------------------------------------------------------------------
  function autoGrow() {
    const ta = input();
    ta.style.height = 'auto';
    ta.style.height = Math.min(ta.scrollHeight, 200) + 'px';
  }

  function updateSendState() {
    const btn = $('#send-btn');
    btn.disabled = !S.run && !input().value.trim();
  }


  function setSending(on) {
    const btn = $('#send-btn');
    btn.classList.toggle('is-stop', on);
    btn.setAttribute('aria-label', on ? 'Stop' : 'Send');
    btn.querySelector('.send-label').textContent = on ? 'Stop' : 'Send';
    updateSendState();
  }

  async function onSendClick() {
    if (S.run) {
      stopRun();
      return;
    }
    const ta = input();
    const text = ta.value;
    if (!text.trim()) return;
    const att = S.attachment;
    ta.value = '';
    S.attachment = null;
    renderAttachment();
    autoGrow();
    updateSendState();
    const ok = await send(text, att);
    if (!ok) {
      if (!ta.value) {
        ta.value = text;
        autoGrow();
      }
      if (att && !S.attachment) S.attachment = att;
      renderAttachment();
      updateSendState();
    }
  }

  // ---------------------------------------------------------------------------
  // Paperclip: attach a recording (mp4, mov, mkv, webm). It becomes "the most recent file" for the editor.
  // ---------------------------------------------------------------------------
  function renderAttachment() {
    const row = $('#attach-row');
    const att = S.attachment;
    row.hidden = !att;
    if (!att) {
      row.replaceChildren();
      return;
    }
    row.replaceChildren(
      el('span', { class: 'label-sm', text: 'Attached' }),
      el('span', { class: 'attach-chip', title: att.path }, [
        el('span', { class: 'attach-name', text: att.name }),
        el('button', {
          class: 'attach-remove', type: 'button', text: '\u00d7', 'aria-label': 'Remove attachment',
          on: { click: () => { S.attachment = null; renderAttachment(); updateSendState(); } },
        }),
      ]),
    );
  }

  async function pickAttachment(button) {
    await withBusy(button, async () => {
      const picked = await api.editor.pickVideo();
      if (!picked) return;
      S.attachment = { path: picked.path, name: picked.name };
      renderAttachment();
      updateSendState();
      input().focus();
    });
  }

  function openWith(text) {
    MM.showTab('chat');
    if (S.run) return;
    S.activeId = null;
    setHeader(null);
    showEmpty();
    renderList();
    const ta = input();
    ta.value = text;
    autoGrow();
    updateSendState();
    ta.focus();
    ta.setSelectionRange(ta.value.length, ta.value.length);
  }

  // ---------------------------------------------------------------------------
  // Skills row
  // ---------------------------------------------------------------------------
  async function refreshSkills() {
    const rows = await quiet(M.skillList, []);
    S.skills = (Array.isArray(rows) ? rows : [])
      .map((s) => (typeof s === 'string' ? { name: s } : s))
      .map((s) => ({ ...s, id: s.id || s.name, name: s.name || s.id }))
      .filter((s) => s && s.id);
    renderSkillRow();
  }

  function renderSkillRow() {
    const row = $('#skill-row');
    if (!S.skills.length) {
      row.replaceChildren(el('span', { class: 'hint', text: 'Skills: none yet. Add one under Skills.' }));
      return;
    }
    const chips = S.skills.map((s) => {
      const on = S.selected.has(s.id);
      return el('button', {
        class: 'chip skill-chip' + (on ? ' is-on' : ''),
        type: 'button',
        'aria-pressed': on ? 'true' : 'false',
        title: s.description || s.name,
        text: s.name || s.id,
        on: {
          click: () => {
            if (S.selected.has(s.id)) S.selected.delete(s.id);
            else S.selected.add(s.id);
            saveSelected();
            setHeader(null === S.activeId ? null : $('#chat-title').textContent);
            renderSkillRow();
          },
        },
      });
    });
    row.replaceChildren(el('span', { class: 'label-sm', text: 'Skills:' }), ...chips);
  }

  // ---------------------------------------------------------------------------
  // Setup
  // ---------------------------------------------------------------------------
  function setup() {
    $('#new-chat').addEventListener('click', newChat);
    $('#conv-list').addEventListener('click', onListClick);
    $('#conv-list').addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && e.target.classList.contains('conv-item')) openConv(e.target.dataset.id);
    });

    let searchTimer = null;
    $('#conv-search').addEventListener('input', () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(refreshList, 220);
    });

    const ta = input();
    ta.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        onSendClick();
      }
    });
    ta.addEventListener('input', () => {
      autoGrow();
      updateSendState();
    });
    $('#send-btn').addEventListener('click', onSendClick);
    $('#attach-btn').addEventListener('click', (e) => pickAttachment(e.currentTarget).catch((err) => toast(err.message, 'error')));
    renderAttachment();

    $('#starters').addEventListener('click', (e) => {
      const btn = e.target.closest('[data-prompt]');
      if (!btn) return;
      ta.value = btn.dataset.prompt;
      autoGrow();
      updateSendState();
      ta.focus();
      ta.setSelectionRange(ta.value.length, ta.value.length);
    });

    col().addEventListener('click', (e) => {
      const link = e.target.closest('.md-link');
      if (link) {
        e.preventDefault();
        api.openExternal(link.dataset.href).catch((err) => toast(err.message, 'error'));
        return;
      }
      const head = e.target.closest('.tool-head');
      if (head) return; // handled by the card's own listener
    });

    $('#br-send-chat').addEventListener('click', async (e) => {
      await withBusy(e.currentTarget, async () => {
        const handles = await api.browser.captured().catch(() => []);
        if (!handles || !handles.length) {
          toast('Capture leads on a page first', 'info');
          return;
        }
        const list = handles.map((h) => '- ' + h).join('\n');
        openWith(`Here are creators I captured from the browser:\n${list}\n\nDraft a short, specific DM for each one. Mention something from their channel.`);
      }).catch(() => {});
    });

    setSending(false);
    setHeader(null);
    showEmpty();
    refreshSkills();
    refreshList();
  }

  MM.chat = {
    refresh() {
      refreshSkills();
      refreshList();
    },
    openWith,
    send,
    refreshSkills,
  };
  MM.onBoot.push(setup);
})();
