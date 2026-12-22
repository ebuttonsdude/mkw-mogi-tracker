"""Cross-session Mogi finishes, grouped by explicit identity, never by name."""

# Group both databases together before taking means. A missing operator leaves
# the friend's own start intact but contributes nothing to the paired counts.
_TOTALS = """
    COUNT(*) AS race_count, AVG(position) AS average_finish,
    MIN(position) AS best_finish, SUM(position <= 3) AS podium_count,
    COUNT(yours) AS shared, SUM(yours < position) AS wins, SUM(yours > position) AS losses,
    AVG(yours) AS your_average_finish,
    AVG(CASE WHEN yours IS NOT NULL THEN position END) AS friend_average_finish"""


def history_stats(store, schemas, profiles):
    """Read Teams and/or attached FFA in the caller's transaction, without loading history."""
    session_count = marked = 0
    friends, courses, finishes = {}, {}, []
    for mode, schema in schemas.items():
        if (mode, schema) not in (('mogi', 'main'), ('ffa', 'ffa')):
            raise ValueError('Invalid Mogi statistics scope')
        counts = store._rows(f"""SELECT COUNT(*) AS total, COUNT(you_player_id) AS marked
                                 FROM {schema}.sessions""")[0]
        session_count += counts['total']
        marked += counts['marked']
        for row in store._rows(f"""SELECT mkw_canonical_course(course) AS course,
                                  COUNT(*) AS race_count FROM {schema}.races
                                  WHERE revision > 0 GROUP BY 1"""):
            course = courses.setdefault(row['course'], {
                'course': row['course'], 'race_count': 0, 'your_race_count': 0,
                'your_average_finish': None, 'friend_finishes': {}})
            course['race_count'] += row['race_count']

        # A legacy Standings flag stays local even if another folder has the same name.
        columns = store._rows(f'PRAGMA {schema}.table_info(players)')
        key = f"'{mode}:' || p.id"
        if any(c['name'] == 'friend_profile_id' for c in columns):
            key = f'COALESCE(p.friend_profile_id, {key})'
        for friend in store._rows(f"""SELECT {key} AS id, MIN(p.name) AS name FROM {schema}.players p
                                    WHERE p.active=1 AND p.is_friend=1 GROUP BY 1"""):
            pid = friend['id']
            friends[pid] = {'player_id': pid, 'name': profiles.get(pid, friend['name']),
                            'race_count': 0, 'wins': 0, 'losses': 0, 'courses': [],
                            'your_average_finish': None, 'friend_average_finish': None}

        # Join within each database before UNION ALL: race and player IDs need
        # not be unique between the two stores. No bind list scales with marks.
        finishes.append(f"""
            SELECT CASE WHEN p.id=s.you_player_id THEN 'you' ELSE {key} END AS player_id,
                   mkw_canonical_course(r.course) AS course, pl.position, me.position AS yours
            FROM {schema}.sessions s
            JOIN {schema}.players p ON p.session_id=s.id AND p.active=1
            JOIN {schema}.races r ON r.session_id=s.id AND r.revision>0
            JOIN {schema}.placements pl ON pl.race_id=r.id AND pl.revision=r.revision AND pl.player_id=p.id
            LEFT JOIN {schema}.placements me ON me.race_id=r.id AND me.revision=r.revision
                                             AND me.player_id=s.you_player_id
            WHERE p.is_friend=1 OR p.id=s.you_player_id""")

    names = {pid: friend['name'] for pid, friend in friends.items()}
    if marked:
        names['you'] = profiles.get('you', 'You')
    players = {pid: {'player_id': pid, 'name': name, 'race_count': 0, 'best_finish': None,
                     'average_finish': None, 'podium_count': 0} for pid, name in names.items()}
    if players:
        # NULL course denotes the overall row. Both aggregations use raw places.
        rows = store._rows(f"""WITH finishes AS ({' UNION ALL '.join(finishes)})
            SELECT player_id, course, {_TOTALS} FROM finishes GROUP BY player_id, course
            UNION ALL
            SELECT player_id, NULL, {_TOTALS} FROM finishes GROUP BY player_id""")
        for row in rows:
            pid, course = row['player_id'], row['course']
            if course is None:
                players[pid].update({k: row[k] for k in ('race_count', 'average_finish', 'best_finish', 'podium_count')})
            elif pid == 'you':
                courses[course].update(your_race_count=row['race_count'], your_average_finish=row['average_finish'])
            else:
                courses[course]['friend_finishes'][pid] = {
                    'race_count': row['race_count'], 'average_finish': row['average_finish']}
            if pid != 'you' and row['shared']:
                matchup = {k: row[k] for k in ('wins', 'losses', 'your_average_finish', 'friend_average_finish')}
                matchup['race_count'] = row['shared']
                if course is None:
                    friends[pid].update(matchup)
                else:
                    friends[pid]['courses'].append({'course': course, **matchup})

    def by_frequency(row):
        return -row['race_count'], row['course']

    for friend in friends.values():
        friend['courses'].sort(key=by_frequency)
    return {'you_player_id': 'you' if marked else None,
            'your_average_finish': players['you']['average_finish'] if marked else None,
            'session_count': session_count, 'marked_session_count': marked,
            'players': sorted(players.values(), key=lambda p: (p['average_finish'] or 13, p['name'], p['player_id'])),
            'courses': sorted(courses.values(), key=by_frequency),
            'friends': sorted(friends.values(), key=lambda f: (f['name'], f['player_id'])),
            'course_trends': course_trends(store, schemas)}


def course_trends(store, schemas, session_id=None):
    """The marked operator's confirmed finishes, oldest first, by canonical course.

    Shared by the cross-session scope and session_stats, which passes the
    loaded ``session_id`` so other marked sessions never leak in. Only the
    session's You marker contributes a finish, current revisions only, and no
    history is hydrated. A UNION ALL of the per-schema selects sorts inside
    SQLite: session.started_at with a deterministic mode/session tie-break,
    then the saved history_order (unsaved last), then rowid. The connection
    must already expose mkw_canonical_course (registered once at store init).
    """
    if not schemas:
        return {}
    selects, params = [], []
    where = 'WHERE s.id = ?' if session_id is not None else ''
    for mode, schema in sorted(schemas.items()):
        if (mode, schema) not in (('mogi', 'main'), ('ffa', 'ffa')):
            raise ValueError('Invalid Mogi statistics scope')
        if session_id is not None:
            params.append(session_id)
        selects.append(f"""
            SELECT '{mode}' AS mode, s.started_at, s.id AS session_id, r.history_order,
                   r.history_order IS NULL AS unsorted, r.rowid AS entry_rowid,
                   mkw_canonical_course(r.course) AS course, pl.position
            FROM {schema}.sessions s
            JOIN {schema}.races r ON r.session_id = s.id AND r.revision > 0
            JOIN {schema}.placements pl ON pl.race_id = r.id AND pl.revision = r.revision
                 AND pl.player_id = s.you_player_id
            {where}""")
    trends = {}
    query = f"""SELECT course,position FROM ({' UNION ALL '.join(selects)})
                ORDER BY started_at, mode, session_id, unsorted, history_order, entry_rowid"""
    for row in store._rows(query, params):
        trends.setdefault(row['course'], []).append(row['position'])
    return trends
