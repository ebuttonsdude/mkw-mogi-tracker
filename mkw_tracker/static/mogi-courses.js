'use strict';

// Course order is a display preference. The chart always follows saved race order.
window.MogiCourses = (() => {
  const courseSort = {key: 'races', direction: -1};
  let signature = '', chartRange = 'all';
  const mean = values => values.reduce((sum, value) => sum + value, 0) / values.length;

  // Ten starts at each player's own average keep small samples conservative.
  function adjustedFinish(starts, finish, baseline) {
    return (finish * starts + 10 * baseline) / (starts + 10);
  }

  function groupPicks(stats, selected) {
    const averages = new Map(stats.players.map(p => [p.player_id, p.average_finish]));
    const baselines = [stats.you_player_id, ...selected].map(id => averages.get(id));
    const picks = [];
    for (const course of stats.courses) {
      if (!course.your_race_count || /^unknown course\b/i.test(course.course)) continue;
      const results = [{race_count: course.your_race_count, average_finish: course.your_average_finish},
        ...selected.map(id => course.friend_finishes[id])];
      // Use independent starts, not just the races everyone played together.
      if (results.some(result => !result?.race_count)) continue;
      const scores = results.map((r, i) => adjustedFinish(r.race_count, r.average_finish, baselines[i]));
      const minimum = Math.min(...results.map(result => result.race_count));
      picks.push({name: course.course, results, minimum, score: mean(scores)});
    }
    const established = picks.filter(pick => pick.minimum >= 5);
    return (established.length ? established : picks)
      .sort((a, b) => a.score - b.score || b.minimum - a.minimum || a.name.localeCompare(b.name))
      .slice(0, 3);
  }

  function renderGroup(stats, friends, scope) {
    const choices = $('group-friends'), output = $('group-results');
    const panel = $('group-picks');
    panel.hidden = !stats.you_player_id || !friends.size;
    const checked = () => Array.from(choices.querySelectorAll(':checked'), input => input.value);
    const previous = checked();
    // Never silently substitute a smaller party after someone is unmarked.
    const keep = choices.dataset.scope === scope && previous.every(id => friends.has(id));
    choices.dataset.scope = scope;
    choices.replaceChildren();
    output.replaceChildren();
    if (panel.hidden) return;
    for (const [id, name] of friends) {
      const label = el('label', undefined, 'checkbox-label');
      const input = el('input');
      input.type = 'checkbox';
      input.value = id;
      input.checked = keep && previous.includes(id);
      label.append(input, name);
      choices.append(label);
    }
    function update() {
      const selected = checked();
      output.replaceChildren();
      if (!selected.length) return;
      const picks = groupPicks(stats, selected);
      if (!picks.length) {
        output.append(el('p', 'No named course has confirmed starts for everyone in this group.', 'muted'));
        return;
      }
      const labels = ['You', ...selected.map(id => friends.get(id))];
      const tentative = picks[0].minimum < 5;
      output.append(el('p', tentative ? 'Tentative picks · No course has 5 starts each yet.' :
        'Top picks · At least 5 starts each.', 'pick-heading'));
      const list = el('ol');
      for (const {name, score, results} of picks) {
        const item = el('li');
        const link = el('button', name);
        link.type = 'button';
        link.onclick = () => selectCourse(stats, name);
        item.append(link, el('strong', average(score)),
          el('small', results.map((r, i) =>
            `${labels[i]}: ${average(r.average_finish)} (${startCount(r.race_count)})`).join(' · '), 'muted'));
        list.append(item);
      }
      output.append(list, el('p', 'Lower is better. Each player counts equally, using their own starts and the Best overall adjustment.', 'muted'));
    }
    choices.onchange = update;
    update();
  }

  function selectCourse(stats, name) {
    $('trend-course').value = name;
    showTrend(stats);
    if (matchMedia('(max-width:1100px)').matches) $('course-trend').scrollIntoView({block: 'nearest'});
  }

  function graph(history, offset) {
    const places = history.slice(offset);
    function node(tag, attrs, text) {
      const item = document.createElementNS('http://www.w3.org/2000/svg', tag);
      for (const [key, value] of Object.entries(attrs)) item.setAttribute(key, value);
      if (text !== undefined) item.textContent = text;
      return item;
    }
    const svg = node('svg', {viewBox: '0 0 480 204', role: 'img',
      'aria-label': 'Your finishes, oldest to newest. First place is at the top.'});
    const x = i => places.length === 1 ? 250 : 34 + 432 * i / (places.length - 1);
    const y = place => 14 + (place - 1) * 14;
    for (const place of [1, 3, 6, 9, 12]) {
      svg.append(node('line', {x1: 28, y1: y(place), x2: 472, y2: y(place), stroke: 'var(--line)'}),
        node('text', {x: 20, y: y(place) + 5, 'text-anchor': 'end'}, place));
    }
    const raw = [], rolling = [];
    places.forEach((place, i) => {
      raw.push(`${x(i)},${y(place)}`);
      // Zooming must not recalculate the first four averages without their earlier starts.
      const end = offset + i + 1;
      if (end >= 5) rolling.push(`${x(i)},${y(mean(history.slice(end - 5, end)))}`);
    });
    svg.append(node('polyline', {points: raw.join(' '), class: 'trend-raw'}));
    if (rolling.length > 1) svg.append(node('polyline', {points: rolling.join(' '), class: 'trend-mean'}));
    places.forEach((place, i) => {
      const dot = node('circle', {cx: x(i), cy: y(place), r: places.length > 80 ? 1.8 : 3});
      dot.append(node('title', {}, `Start ${offset + i + 1} · Place ${place}`));
      svg.append(dot);
    });
    svg.append(node('text', {x: 28, y: 195}, `Start ${offset + 1}`),
      node('text', {x: 472, y: 195, 'text-anchor': 'end'}, 'Latest'));
    return svg;
  }

  function showTrend(stats) {
    const course = $('trend-course').value;
    const detail = $('trend-detail');
    const places = Object.hasOwn(stats.course_trends, course) ? stats.course_trends[course] : [];
    const range = $('trend-range');
    range.disabled = places.length <= 10;
    range.value = range.disabled ? 'all' : chartRange;
    for (const btn of $('stats-courses').querySelectorAll('tbody button')) {
      btn.setAttribute('aria-pressed', String(btn.value === course));
    }
    if (!places.length) {
      detail.replaceChildren(el('p', 'No confirmed starts for you on this course.', 'muted'));
      return;
    }
    const recent = places.slice(-5);
    const metrics = el('div', undefined, 'trend-metrics');
    for (const [label, value] of [['Starts', places.length], ['Average', average(mean(places))],
      [`Last ${recent.length} avg.`, average(mean(recent))]]) {
      const metric = el('div');
      metric.append(el('span', label, 'muted'), el('strong', value));
      metrics.append(metric);
    }
    const offset = range.value === '10' ? places.length - 10 : 0;
    const legend = el('div', undefined, 'trend-legend muted');
    legend.append(el('span', 'Finish'));
    if (places.length >= 6) legend.append(el('span', '5-start average'));
    detail.replaceChildren(metrics, graph(places, offset), legend);
    if (places.length >= 10) {
      const change = earlier => {
        const delta = earlier.reduce((sum, place, i) => sum + place - recent[i], 0) / recent.length;
        if (!delta) return 'unchanged';
        const amount = Math.abs(delta);
        return `${average(amount)} ${amount === 1 ? 'place' : 'places'} ${delta > 0 ? 'better' : 'worse'}`;
      };
      detail.append(el('p', `Last 5 vs. first 5: ${change(places.slice(0, 5))}.`));
      if (places.length > 10) detail.append(el('p', `Last 5 vs. previous 5: ${change(places.slice(-10, -5))}.`));
    } else {
      detail.append(el('p', 'After 10 starts, compare your first and latest five finishes.', 'muted'));
    }
    detail.append(el('p', `Latest finishes, oldest first: ${recent.join(' · ')}`, 'muted'));
  }

  // Keep sorting local to each table, even when several friends are expanded.
  function sortTable(grid, columns, rows, sort) {
    grid.classList.add('sortable-courses');
    const body = grid.tBodies[0];
    const controls = new Map();
    function control(th, label, key, get, count) {
      const btn = el('button', label);
      btn.type = 'button';
      if (th.firstChild) btn.setAttribute('aria-label', th.textContent + ' starts');
      btn.onclick = () => {
        sort.direction = key === sort.key ? -sort.direction : count ? -1 : 1;
        sort.key = key;
        order();
        grid.parentElement.scrollTop = 0;
      };
      th.append(btn);
      controls.set(key, {get, btn, th});
    }
    columns.forEach((col, index) => {
      const th = grid.tHead.rows[0].cells[index];
      th.replaceChildren();
      if (col.title) th.title = col.title;
      control(th, col.label, col.key, col.get, col.count);
      if (col.starts) control(th, 'Starts', 'starts:' + col.key, col.starts, true);
    });
    function order() {
      for (const {btn, th} of controls.values()) {
        th.removeAttribute('aria-sort');
        btn.removeAttribute('data-direction');
      }
      const {get, btn, th} = controls.get(sort.key);
      th.setAttribute('aria-sort', sort.direction === 1 ? 'ascending' : 'descending');
      btn.dataset.direction = th.getAttribute('aria-sort');
      rows.sort(({course: a}, {course: b}) => {
        const left = get(a), right = get(b);
        // Missing averages stay last in either direction; zero starts is a real count.
        if ((left == null) !== (right == null)) return left == null ? 1 : -1;
        const diff = typeof left === 'string' ? left.localeCompare(right) : left - right;
        const tie = sort.key === 'best' ? b.your_race_count - a.your_race_count : 0;
        return sort.direction * diff || tie || a.course.localeCompare(b.course);
      });
      body.replaceChildren(...rows.map(item => item.row));
    }
    if (!controls.has(sort.key)) {
      sort.key = controls.has('races') ? 'races' : columns[1].key;
      sort.direction = controls.has('races') ? -1 : 1;
    }
    order();
  }

  function render(stats, friends, compare) {
    const marked = stats.you_player_id != null;
    const scope = $('session-stats').dataset.scope;
    const next = JSON.stringify([scope, stats.you_player_id, stats.courses, stats.course_trends, [...friends], compare]);
    if (next === signature) return; // Keep keyboard focus and scroll position across polls.
    renderGroup(stats, friends, scope);
    $('compare-help').hidden = !compare;
    $('best-overall-help').hidden = !marked || compare;
    $('course-trend').hidden = !marked;
    const picker = $('trend-course');
    if (marked) {
      const previous = picker.value;
      const choices = [...stats.courses].sort((a, b) => a.course.localeCompare(b.course));
      picker.replaceChildren(...choices.map(c =>
        new Option(c.your_race_count ? c.course : c.course + ' · No starts', c.course)));
      picker.value = choices.some(c => c.course === previous) ? previous :
        (stats.courses.find(c => c.your_race_count) || stats.courses[0]).course;
      picker.onchange = () => showTrend(stats);
      $('trend-range').onchange = event => {
        chartRange = event.target.value;
        showTrend(stats);
      };
    }
    const columns = [{key: 'course', label: 'Course', get: c => c.course}];
    const mine = c => c.your_average_finish;
    const starts = c => c.your_race_count;
    if (compare) {
      if (marked) columns.push({key: 'avg', label: 'You', get: mine, starts});
      for (const [id, label] of friends) {
        columns.push({key: 'friend:' + id, label, get: c => c.friend_finishes[id]?.average_finish,
          starts: c => c.friend_finishes[id]?.race_count ?? 0});
      }
    } else {
      columns.push({key: 'races', label: 'Room races', get: c => c.race_count, count: true});
      if (marked) columns.push({key: 'starts:avg', label: 'Your starts', get: starts, count: true},
        {key: 'avg', label: 'Your average', get: mine},
        {key: 'best', label: 'Best overall', get: c => c.your_race_count < 5 ? null :
          adjustedFinish(c.your_race_count, c.your_average_finish, stats.your_average_finish)});
    }
    const [grid] = table(columns.map(col => col.label));
    const rows = stats.courses.map(course => {
      const row = el('tr');
      const title = courseTitle(course);
      if (marked) {
        const btn = el('button');
        btn.type = 'button';
        btn.value = course.course;
        btn.append(title);
        btn.onclick = () => selectCourse(stats, course.course);
        cell(row, btn);
      } else cell(row, title);
      for (const col of columns.slice(1)) {
        const number = col.get(course);
        const td = cell(row, col.count ? number : average(number), col.key === 'avg' ? 'your-average' : '');
        if (col.key === 'best' && number == null) td.title = 'At least 5 personal starts required';
        if (col.starts) td.append(el('small', startCount(col.starts(course)), 'muted'));
      }
      return {course, row};
    });
    sortTable(grid, columns, rows, courseSort);
    $('stats-courses').replaceChildren(grid);
    if (marked) showTrend(stats);
    signature = next;
  }

  function setupRename() {
    const dialog = $('course-rename');
    const source = $('rename-source'), target = $('rename-target');
    const preview = $('rename-preview'), status = $('rename-status');
    const apply = $('rename-apply'), cancel = $('rename-cancel');
    let courses, mode, generation = 0;
    function update() {
      const row = courses.get(source.value), name = target.value.trim();
      preview.replaceChildren();
      apply.disabled = !row || !name || name === row.course;
      apply.textContent = 'Rename matches';
      if (!row) return;
      const count = row.teams + row.ffa;
      const races = count === 1 ? '1 race' : `${count} races`;
      preview.append(el('strong', `${races} · ${row.teams} Teams · ${row.ffa} FFA · ${row.pending} pending`));
      preview.append(`“${row.course}”`);
      if (apply.disabled) return;
      preview.append(` → “${name}”`);
      if (courses.has(name)) preview.append('\nThis name is already in use. Those races will share one course name.');
      apply.textContent = 'Rename ' + races;
    }
    async function open() {
      if (!state || dialog.open) return;
      if (timingEditing) {
        message('Finish or cancel your race chapter edit before renaming courses.', true);
        return;
      }
      const request = ++generation;
      mode = state.tracker_mode;
      courses = new Map();
      source.replaceChildren();
      target.value = '';
      source.disabled = target.disabled = true;
      update();
      status.textContent = 'Loading saved names…';
      dialog.showModal();
      try {
        const data = await api('/api/mogi/courses');
        if (request !== generation || !dialog.open) return;
        source.add(new Option('Choose an exact name', ''));
        // List unknowns first and distinguish repeated spaces hidden by HTML.
        const unknown = name => Number(/^unknown course/i.test(name));
        const sorted = [...data.courses].sort((a, b) => unknown(b.course) - unknown(a.course));
        for (const row of sorted) {
          courses.set(row.course, row);
          const label = row.course.replace(/ {2,}/g, spaces => '␠'.repeat(spaces.length));
          source.add(new Option(`${label} (${row.teams + row.ffa})`, row.course));
        }
        const names = new Set([...data.suggestions, ...courses.keys()]);
        $('rename-suggestions').replaceChildren(...Array.from(names, name => new Option(name, name)));
        status.textContent = courses.size ? '' : 'No Mogi races to rename.';
        source.disabled = target.disabled = !courses.size;
        source.focus();
      } catch (error) {
        if (request === generation) status.textContent = error.message;
      }
    }
    source.onchange = target.oninput = update;
    apply.onclick = async () => {
      const row = courses.get(source.value);
      if (!dialog.open || !row || apply.disabled) return;
      source.disabled = target.disabled = apply.disabled = cancel.disabled = true;
      status.textContent = 'Renaming…';
      let result;
      try {
        result = await api('/api/mogi/courses', 'PATCH', {
          source: row.course, target: target.value.trim(), revision: row.revision, expected_tracker_mode: mode
        });
      } catch (error) {
        status.textContent = error.message + ' Close and reopen to review the latest names.';
        return;
      } finally {
        cancel.disabled = false;
      }
      dialog.close();
      message(`Renamed “${result.source}” to “${result.target}” in ${result.renamed} Mogi ${result.renamed === 1 ? 'race' : 'races'}.`);
      await refresh(false, true).catch(error => message('Course renamed, but the dashboard could not refresh. ' + error.message, true));
    };
    cancel.onclick = () => dialog.close();
    dialog.oncancel = event => { if (cancel.disabled) event.preventDefault(); };
    // A disabled action outside the open dialog would block background redraws.
    dialog.onclose = () => { if (!dialog.open) apply.disabled = false; };
    $('stats-rename').onclick = $('migration-rename').onclick = open;
  }

  return {render, setupRename, sortTable};
})();
