'use strict';

// Course order is a display preference. The chart always follows saved race order.
window.MogiCourses = (() => {
  let sortKey = 'races', direction = -1, signature = '', chartRange = 'all';
  const mean = values => values.reduce((sum, value) => sum + value, 0) / values.length;

  function bestOverall(course, baseline) {
    const starts = course.your_race_count;
    if (starts < 5 || !Number.isFinite(baseline)) return null;
    // Ten starts at the operator's own average keep small samples conservative.
    return (course.your_average_finish * starts + 10 * baseline) / (starts + 10);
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

  function render(stats, friends, compare) {
    const marked = stats.you_player_id != null;
    const next = JSON.stringify([marked, stats.courses, stats.course_trends, [...friends], compare]);
    if (next === signature) return; // Keep keyboard focus and scroll position across polls.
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
        {key: 'best', label: 'Best overall', get: c => bestOverall(c, stats.your_average_finish)});
    }
    const [grid, body] = table(columns.map(col => col.label));
    const controls = new Map();
    function control(th, label, key, get, count) {
      const btn = el('button', label);
      btn.type = 'button';
      if (th.firstChild) btn.setAttribute('aria-label', th.textContent + ' starts');
      btn.onclick = () => {
        direction = key === sortKey ? -direction : count ? -1 : 1;
        sortKey = key;
        order();
        $('stats-courses').scrollTop = 0;
      };
      th.append(btn);
      controls.set(key, {get, btn, th});
    }
    columns.forEach((col, index) => {
      const th = grid.tHead.rows[0].cells[index];
      th.replaceChildren();
      control(th, col.label, col.key, col.get, col.count);
      if (col.starts) control(th, 'Starts', 'starts:' + col.key, col.starts, true);
    });
    const rows = stats.courses.map(course => {
      const row = el('tr');
      const title = courseTitle(course);
      if (marked) {
        const btn = el('button');
        btn.type = 'button';
        btn.value = course.course;
        btn.append(title);
        btn.onclick = () => {
          picker.value = course.course;
          showTrend(stats);
          if (matchMedia('(max-width:1100px)').matches) $('course-trend').scrollIntoView({block: 'nearest'});
        };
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
    function order() {
      for (const {btn, th} of controls.values()) {
        th.removeAttribute('aria-sort');
        btn.removeAttribute('data-direction');
      }
      const {get, btn, th} = controls.get(sortKey);
      th.setAttribute('aria-sort', direction === 1 ? 'ascending' : 'descending');
      btn.dataset.direction = th.getAttribute('aria-sort');
      rows.sort(({course: a}, {course: b}) => {
        const left = get(a), right = get(b);
        // Missing averages stay last in either direction; zero starts is a real count.
        if ((left == null) !== (right == null)) return left == null ? 1 : -1;
        const diff = typeof left === 'string' ? left.localeCompare(right) : left - right;
        const tie = sortKey === 'best' ? b.your_race_count - a.your_race_count : 0;
        return direction * diff || tie || a.course.localeCompare(b.course);
      });
      body.replaceChildren(...rows.map(item => item.row));
    }
    if (!controls.has(sortKey)) {
      sortKey = compare ? columns[1].key : 'races';
      direction = compare ? 1 : -1;
    }
    order();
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

  return {render, setupRename};
})();
