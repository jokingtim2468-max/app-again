/* Skills view: list markdown skills, edit user skills, create a new one.
 * Built-in skills are read-only; "Duplicate as my skill" makes an editable copy. */
(function () {
  'use strict';

  const MM = window.MM;
  const { M, el, $, call, quiet, toast, withBusy } = MM;
  const md = window.Markdown;

  const S = { skills: [], selected: null, dirty: false };

  const form = () => $('#skill-form');

  function normalize(s) {
    return {
      name: String(s.name || '').trim(),
      description: s.description || '',
      body: s.body || s.content || '',
      source: s.source || (s.builtin ? 'builtin' : 'user'),
    };
  }

  async function refresh() {
    const rows = await quiet(M.skillList, []);
    S.skills = (Array.isArray(rows) ? rows : []).map((s) => normalize(typeof s === 'string' ? { name: s } : s));
    renderList();
    if (S.selected) {
      const again = S.skills.find((s) => s.name === S.selected.name);
      if (again) select(again.name, false);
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
    list.replaceChildren(...S.skills.map((s) => el('button', {
      class: 'skill-item' + (S.selected && S.selected.name === s.name ? ' is-active' : ''),
      type: 'button',
      role: 'option',
      'aria-selected': S.selected && S.selected.name === s.name ? 'true' : 'false',
      'data-name': s.name,
    }, [
      el('span', { class: 'skill-name', text: s.name }),
      el('span', { class: 'skill-meta', text: (s.source === 'builtin' ? 'Built-in' : 'Mine') + (s.description ? ' - ' + s.description : '') }),
    ])));
  }

  function showEmpty() {
    S.selected = null;
    $('#skill-empty').hidden = false;
    form().hidden = true;
    renderList();
  }

  function select(name, announce) {
    const skill = S.skills.find((s) => s.name === name);
    if (!skill) return showEmpty();
    if (S.dirty && announce !== false && !window.confirm('Discard unsaved changes?')) return undefined;
    S.selected = skill;
    S.dirty = false;
    const f = form();
    f.name.value = skill.name;
    f.description.value = skill.description;
    f.body.value = skill.body;
    const builtin = skill.source === 'builtin';
    f.name.readOnly = builtin;
    f.description.readOnly = builtin;
    f.body.readOnly = builtin;
    $('#skill-save').hidden = builtin;
    $('#skill-delete').hidden = builtin;
    $('#skill-duplicate').hidden = !builtin;
    $('#skill-empty').hidden = true;
    f.hidden = false;
    updatePreview();
    renderList();
    return undefined;
  }

  function updatePreview() {
    $('#skill-preview').innerHTML = md.render(form().body.value);
  }

  function newSkill() {
    const base = 'my-skill';
    let name = base;
    let n = 2;
    while (S.skills.some((s) => s.name === name)) name = `${base}-${n++}`;
    S.selected = { name, description: '', body: '# ' + name + '\n\nWrite the instructions the assistant should follow.', source: 'user', isNew: true };
    const f = form();
    f.name.value = name;
    f.description.value = '';
    f.body.value = S.selected.body;
    f.name.readOnly = false;
    f.description.readOnly = false;
    f.body.readOnly = false;
    $('#skill-save').hidden = false;
    $('#skill-delete').hidden = true;
    $('#skill-duplicate').hidden = true;
    $('#skill-empty').hidden = true;
    f.hidden = false;
    S.dirty = true;
    updatePreview();
    renderList();
    f.name.focus();
  }

  async function save(button) {
    const f = form();
    const name = f.name.value.trim();
    if (!/^[a-z0-9][a-z0-9-]{0,60}$/i.test(name)) {
      toast('Name: letters, numbers and dashes only', 'error');
      return;
    }
    const skill = { name, description: f.description.value.trim(), body: f.body.value, source: 'user' };
    await withBusy(button, async () => {
      await call(M.skillSave, skill);
      toast('Skill saved', 'success');
    }).catch(() => {});
    S.dirty = false;
    await refresh();
    select(name, false);
  }

  async function remove(button) {
    if (!S.selected || S.selected.source === 'builtin') return;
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
    const name = S.selected.name;
    await withBusy(button, async () => {
      if (!S.selected.isNew) await call(M.skillRemove, name);
      toast('Skill deleted', 'success');
    }).catch(() => {});
    S.selected = null;
    S.dirty = false;
    await refresh();
    showEmpty();
  }

  function duplicate() {
    if (!S.selected) return;
    const copy = S.selected.name + '-mine';
    let name = copy;
    let n = 2;
    while (S.skills.some((s) => s.name === name)) name = `${copy}-${n++}`;
    S.selected = { name, description: S.selected.description, body: S.selected.body, source: 'user', isNew: true };
    const f = form();
    f.name.value = name;
    f.description.value = S.selected.description;
    f.body.value = S.selected.body;
    f.name.readOnly = false;
    f.description.readOnly = false;
    f.body.readOnly = false;
    $('#skill-save').hidden = false;
    $('#skill-delete').hidden = true;
    $('#skill-duplicate').hidden = true;
    S.dirty = true;
    updatePreview();
    f.name.focus();
  }

  function setup() {
    $('#skill-list').addEventListener('click', (e) => {
      const item = e.target.closest('.skill-item');
      if (item) select(item.dataset.name);
    });
    $('#skill-new').addEventListener('click', () => {
      if (S.dirty && !window.confirm('Discard unsaved changes?')) return;
      newSkill();
    });
    const f = form();
    f.addEventListener('input', () => {
      S.dirty = true;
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
