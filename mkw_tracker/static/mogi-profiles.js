'use strict';
// One editor for You and each named friend. Only an explicit save writes markers.
(() => {
  const section = $('migration-section');
  const editor = $('profile-editor');
  const person = $('profile-person');
  const name = $('profile-name');
  const search = $('profile-search');
  const review = $('profile-review');
  const status = $('profile-status');
  const save = $('profile-save');
  const localTime = new Intl.DateTimeFormat(undefined, {dateStyle: 'medium', timeStyle: 'medium'});
  let data, profile, rows = [];

  function changed() {
    return name.value !== (data.profiles[profile] || '') || rows.some(r => r.select.value !== r.saved);
  }
  function discard() {
    return !data || !changed() || window.confirm('Discard unsaved display name and player selections?');
  }
  function preview() {
    const query = search.value.trim().toLowerCase();
    let changes = 0, ambiguous = 0, shown = 0;
    for (const row of rows) {
      const {select, saved, hint, item} = row;
      let reason = '';
      if (!saved && !row.manual) {
        const matches = query ? row.players.filter(p => p.name.toLowerCase().includes(query)) : [];
        const match = matches.length === 1 && !matches[0].disabled ? matches[0] : null;
        select.value = match?.id || '';
        if (matches.length > 1) reason = 'Multiple matches';
        else if (matches.length && !match) reason = 'Already marked';
        if (reason) ambiguous++;
      }
      const dirty = select.value !== saved;
      if (dirty) changes++;
      hint.textContent = reason || (dirty ? !select.value ? 'Clear' : row.manual ? 'Changed' : 'Suggested' : saved ? 'Saved' : '');
      hint.className = reason ? 'profile-warning' : dirty ? 'profile-change' : 'muted';
      item.hidden = review.checked && !dirty && !reason;
      if (!item.hidden) shown++;
    }
    $('profile-count').textContent = `${shown} of ${rows.length} sessions · ${changes} changes · ${ambiguous} to review`;
    save.disabled = !changed();
  }

  function sessionRow(session) {
    const self = profile === 'you';
    const saved = (self ? session.you_player_id :
      session.players.find(p => p.friend_profile_id === profile)?.id) || '';
    const item = el('div', undefined, 'profile-row');
    const mode = session.mode === 'ffa' ? 'FFA' : 'Teams';
    const started = Date.parse(session.started_at);
    const date = Number.isFinite(started) ? localTime.format(started) : session.started_at;
    const automatic = session.name === 'Session ' + session.started_at;
    const title = el('span', automatic ? date : session.name);
    title.append(el('small', automatic ? mode : `${mode} · ${date}`, 'muted'));
    const hint = el('span');
    const select = el('select');
    select.setAttribute('aria-label', `Player in ${session.name} · ${mode}`);
    select.add(new Option(session.players.length ? 'Not marked' : 'No players', ''));
    const nameCounts = new Map();
    for (const p of session.players) nameCounts.set(p.name, (nameCounts.get(p.name) || 0) + 1);
    const players = session.players.map(p => {
      const owner = p.id === session.you_player_id ? 'you' : p.friend_profile_id;
      const disabled = (owner && owner !== profile) || (self && p.is_friend);
      const label = owner === 'you' ? 'You' : data.profiles[owner] || (p.is_friend ? 'Friend' : '');
      const duplicate = nameCounts.get(p.name) > 1;
      const option = new Option(p.name + (duplicate ? ' · ' + p.id.slice(0, 6) : '') + (label ? ' · ' + label : ''), p.id);
      option.disabled = Boolean(disabled);
      select.add(option);
      return {id: p.id, name: p.name, disabled};
    });
    select.value = saved;
    select.disabled = !players.length;
    item.append(title, hint, select);
    const row = {session, item, hint, select, saved, players};
    select.onchange = () => { row.manual = true; preview(); };
    return row;
  }

  function edit(id) {
    profile = id;
    person.value = id;
    name.value = data.profiles[id] || '';
    name.placeholder = id === 'you' ? 'You' : 'Friend’s name';
    search.value = '';
    review.checked = false;
    $('profile-remove').hidden = id === 'you' || id === 'new';
    rows = data.sessions.map(sessionRow);
    $('profile-rows').replaceChildren(...rows.map(r => r.item));
    $('profile-rows').scrollTop = 0;
    status.textContent = '';
    preview();
  }
  async function request(body) {
    if (editor.disabled) return;
    editor.disabled = true;
    status.textContent = body ? 'Saving…' : 'Loading sessions…';
    try {
      data = await api('/api/mogi/profiles', body ? 'PATCH' : 'GET', body);
      person.replaceChildren(new Option('You', 'you'), ...Object.entries(data.profiles)
        .filter(([id]) => id !== 'you').map(([id, label]) => new Option('Friend · ' + label, id)),
        new Option('+ Add friend', 'new'));
      editor.hidden = false;
      edit(data.profile_id || (data.profiles[profile] ? profile : 'you'));
      if (body) {
        status.textContent = body.remove ? 'Friend removed.' : 'Selections saved.';
        await refresh(false, true);
      }
    } catch (error) {
      status.textContent = error.message;
    } finally {
      editor.disabled = false;
    }
  }

  person.onchange = () => {
    if (!discard()) { person.value = profile; return; }
    edit(person.value);
    if (profile === 'new') name.focus();
  };
  name.oninput = () => { save.disabled = !changed(); };
  search.oninput = preview;
  review.onchange = preview;
  save.onclick = () => {
    const changes = rows.filter(r => r.select.value !== r.saved).map(({session, select}) =>
      ({mode: session.mode, session_id: session.id, player_id: select.value || null}));
    request({profile_id: profile === 'new' ? null : profile, name: name.value.trim(), changes, revision: data.revision});
  };
  $('profile-remove').onclick = () => {
    if (window.confirm(`Remove ${data.profiles[profile]} and unmark this friend in all sessions? Scores are not changed.`)) {
      request({profile_id: profile, remove: true, revision: data.revision});
    }
  };
  $('profile-reload').onclick = () => { if (discard()) request(); };
  section.ontoggle = () => { if (section.open && (!data || !changed())) request(); };
  $('manage-profiles').onclick = () => {
    selectTab('settings');
    if (section.open && data && !changed()) request();
    section.open = true;
    section.querySelector('summary').focus();
    section.scrollIntoView({block: 'start'});
  };
})();
