/* Skills view: list markdown skills, edit user skills, create one.
 * Core keys skills by id. Saving sends full markdown with frontmatter (id must match).
 * Built-in skills are read-only; "Duplicate as my skill" makes an editable copy. */
(function () {
  'use strict';

  const MM = window.MM;
  const { M, el, $, call, quiet, toast, withBusy } = MM;
  const md = window.Markdown;
  const ID_OK = /^[a-z0-9][a-z0-9-]{0,60}$/;

  const S = { skills: [], current: null, dirty: false };

  const form = () => $('#skill-form');

  function slug(text) {
    return String(text || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60) || 'my-skill';
  }

  function uniqueId(base) {
    let id = base;
    let n = 2;
    while (S.skills.some((s) => s.id === id)) id = `${base.replace(/-\d+$/, '')}-${n++}`;
    return id;
  }

  // Frontmatter in the same shape core's toMarkdown writes.
  function toMarkdown(skill) {
    const esc = (v) => String(v || '').replace(/\r?\n/g, ' ').replace(/"/g, "'");
    return [
      '---',
      `id: ${skill.id}`,
      `name: "${esc(skill.name)}"`,
      `description: "${esc(skill.description)}"`,
      'default: false',
      '---',
      '',
      String(skill.body || '').trim(),
      '',
    ].join('\n');
  }

  async function refresh() {
    const rows = await quiet(M.skillList, []);
    S.skills = (Array.isArray(rows) ? rows : []).map((s) => ({
      id: s.id || s.name,
      name: s.name || s.id,
      description: s.description || '',
      source: s.source || 'user',
    }));
    renderList();
    if (S.current && !S.dirty) {
      const again = S.skills.find((s) => s.id === S.current.id);
      if (again) await select(again.id);
      else showEmpty();
    }
    if (MM.chat && MM.chat.refreshSkills) MM.chat.refreshSkills();
  }

  function renderList() {
    const list = $('#skill-list');
    if (!S.skills.length) {
      list.replaceChildren(el('div', { class: 'empty', text: 'No skills yet.' }));
      return;
    }
    list.replaceChildren(...S.skills.map((s) => {
      const active = S.current && S.current.id === s.id;
      return el('button', {
        class: 'skill-item' + (active ? ' is-active' : ''),
        type: 'button',
        role: 'option',
        'aria-selected': active ? 'true' : 'false',
        'data-id': s.id,
      }, [
        el('span', { class: 'skill-name', text: s.name }),
        el('span', { class: 'skill-meta', text: (s.source === 'builtin' ? 'Built-in' : 'Mine') + (s.description ? ' - ' + s.description : '') }),
      ]);
    }));
  }

  function showEmpty() {
    S.current = null;
    S.dirty = false;
    $('#skill-empty').hidden = false;
    form().hidden = true;
    renderList();
  }

  function fill(skill, { builtin, isNew }) {
    const f = form();
    f.name.value = skill.name;
    f.description.value = skill.description;
    f.body.value = skill.body || '';
    [f.name, f.description, f.body].forEach((node) => { node.readOnly = builtin; });
    $('#skill-save').hidden = builtin;
    $('#skill-delete').hidden = builtin || isNew;
    $('#skill-duplicate').hidden = !builtin;
    $('#skill-empty').hidden = true;
    f.hidden = false;
    updatePreview();
  }

  async function select(id) {
    if (S.dirty && !window.confirm('Discard unsaved changes?')) return;
    const summary = S.skills.find((s) => s.id === id);
    if (!summary) return showEmpty();
    const full = await quiet(M.skillGet, null, id);
    const body = full && (full.body || full.content) || '';
    S.current = { ...summary, body, isNew: false };
    S.dirty = false;
    fill(S.current, { builtin: summary.source === 'builtin', isNew: false });
    renderList();
  }

  function updatePreview() {
    $('#skill-preview').innerHTML = md.render(form().body.value);
  }

  function newSkill() {
    const id = uniqueId('my-skill');
    S.current = { id, name: id, description: '', body: '# My skill\n\nWrite the instructions the assistant should follow.', source: 'user', isNew: true };
    fill(S.current, { builtin: false, isNew: true });
    S.dirty = true;
    renderList();
    form().name.focus();
  }

  function duplicate() {
    if (!S.current) return;
    const f = form();
    const id = uniqueId(slug(S.current.id + '-mine'));
    S.current = { id, name: S.current.name + ' (mine)', description: S.current.description, body: f.body.value, source: 'user', isNew: true };
    fill(S.current, { builtin: false, isNew: true });
    S.dirty = true;
    renderList();
    form().name.focus();
  }

  async function save(button) {
    const f = form();
    if (!S.current) return;
    const id = S.current.isNew ? slug(f.name.value) : S.current.id;
    if (!ID_OK.test(id)) {
      toast('Use letters, numbers and dashes for the name', 'error');
      return;
    }
    const markdownText = toMarkdown({ id, name: f.name.value.trim() || id, description: f.description.value.trim(), body: f.body.value });
    await withBusy(button, async () => {
      await call(M.skillSave, id, markdownText);
      toast('Skill saved', 'success');
    }).catch(() => {});
    S.dirty = false;
    S.current = null;
    await refresh();
    await select(id);
  }

  async function remove(button) {
    if (!S.current || S.current.isNew) return;
    if (!button.dataset.armed) {
      button.dataset.armed = '1';
      button.textContent = 'Confirm delete';
      setTimeout(() => {
        if (!button.isConnected) return;
        delete button.dataset.armed;
        button.textContent = 'Delete';
      }, 3000);
      return;
    }
    const id = S.current.id;
    await withBusy(button, async () => {
      await call(M.skillRemove, id);
      toast('Skill deleted', 'success');
    }).catch(() => {});
    S.dirty = false;
    showEmpty();
    refresh();
  }

  function setup() {
    $('#skill-list').addEventListener('click', (e) => {
      const item = e.target.closest('.skill-item');
      if (item) select(item.dataset.id);
    });
    $('#skill-new').addEventListener('click', () => {
      if (S.dirty && !window.confirm('Discard unsaved changes?')) return;
      newSkill();
    });
    const f = form();
    f.addEventListener('input', () => {
      if (!f.body.readOnly) S.dirty = true;
      updatePreview();
    });
    f.addEventListener('submit', (e) => {
      e.preventDefault();
      save($('#skill-save'));
    });
    $('#skill-delete').addEventListener('click', (e) => remove(e.currentTarget));
    $('#skill-duplicate').addEventListener('click', duplicate);
  }

  MM.skills = { refresh };
  MM.onBoot.push(setup);
})();
