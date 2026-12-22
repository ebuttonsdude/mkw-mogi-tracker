"""Local Mogi profile names and explicit per-roster links. Caller holds app.lock."""
from contextlib import closing, contextmanager
import hashlib
import json
from uuid import uuid4

from .mogi_stats import history_stats
from .store import TrackerStore, _text
from .transfers import plain_file


@contextmanager
def _history(app, scope='all', *, write=False):
    """Use Teams as coordinator. Never activate a mode or create a missing FFA session."""
    if app.tracker_mode == 'ww' or scope not in ('all', 'teams', 'ffa'):
        raise ValueError('Choose a Mogi statistics scope')
    store = app._contexts['mogi'][0]
    schemas = {} if scope == 'ffa' else {'mogi': 'main'}
    path = app.data_dir / 'ffa' / 'tracker.sqlite3'
    if scope != 'teams' and path.exists():
        plain_file(path, app.data_dir)
        store._write('ATTACH DATABASE ? AS ffa', (str(path),))
        schemas['ffa'] = 'ffa'
    try:
        if 'ffa' in schemas and not any(r['name'] == 'friend_profile_id'
                                        for r in store._rows('PRAGMA ffa.table_info(players)')):
            # An installation can have an older FFA database not opened this run.
            with closing(TrackerStore(path, default_format='ffa')):
                pass
        with store._transaction(readonly=not write):
            yield store, schemas
    finally:
        if 'ffa' in schemas:
            store._write('DETACH DATABASE ffa')
    # The Teams store fires on_commit for itself, not the attached FFA store.
    # A changed You marker can also change the live Discord highlight.
    if write and app.tracker_mode == 'ffa':
        app.sync_outputs()


def _profiles(store):
    return {p['id']: p['name'] for p in store._rows('SELECT id,name FROM main.mogi_profiles ORDER BY name,id')}


def statistics(app, scope):
    with _history(app, scope) as (store, schemas):
        return history_stats(store, schemas, _profiles(store))


def _catalog(store, schemas):
    sessions = []
    for mode, schema in schemas.items():
        by_id = {}
        for row in store._rows(f"""SELECT s.id, s.started_at, h.name, s.you_player_id
                FROM {schema}.sessions s JOIN {schema}.history_folders h ON h.id=s.folder_id
                ORDER BY s.rowid DESC"""):
            row.update(mode=mode, players=[])
            by_id[row['id']] = row
            sessions.append(row)
        for p in store._rows(f"""SELECT id,name,session_id,is_friend,friend_profile_id
                FROM {schema}.players WHERE active=1 ORDER BY name,id"""):
            by_id[p.pop('session_id')]['players'].append(p)
    sessions.sort(key=lambda s: s['started_at'], reverse=True)
    data = {'sessions': sessions, 'profiles': _profiles(store)}
    # Include names: a preview built before a rename is no longer trustworthy.
    data['revision'] = hashlib.sha256(json.dumps(data, ensure_ascii=False).encode()).hexdigest()
    return data


def catalog(app):
    with _history(app) as (store, schemas):
        return _catalog(store, schemas)


def save_profile(app, data):
    """Apply only listed session changes; removing an entire friend is explicit."""
    remove = set(data) == {'profile_id', 'revision', 'remove'} and data['remove'] is True
    if not remove and (set(data) != {'profile_id', 'name', 'changes', 'revision'}
                       or not isinstance(data['changes'], list)):
        raise ValueError('Provide profile_id, name, changes and revision')
    with _history(app, write=True) as (store, schemas):
        current = _catalog(store, schemas)
        if data['revision'] != current['revision']:
            raise ValueError('Session list or markers changed. Reload the list and review your selections.')
        profiles = current['profiles']
        profile = data['profile_id']
        if remove:
            if profile == 'you' or profile not in profiles:
                raise ValueError('Choose an existing friend to remove')
            for schema in schemas.values():
                store._write(f"""UPDATE {schema}.players SET is_friend=0,friend_profile_id=NULL
                             WHERE friend_profile_id=?""", (profile,))
            store._write('DELETE FROM mogi_profiles WHERE id=?', (profile,))
            return {'profile_id': 'you', **_catalog(store, schemas)}
        if profile is None:
            profile = str(uuid4())
            if not any(isinstance(c, dict) and c.get('player_id') for c in data['changes']):
                raise ValueError('Select at least one player for a new friend')
        elif profile != 'you' and profile not in profiles:
            raise ValueError('Unknown friend')
        name = data['name']
        if profile == 'you' and name == '':
            store._write("DELETE FROM mogi_profiles WHERE id='you'")
        else:
            name = _text(name, 'Display name')
            if profile != 'you' and name.casefold() == 'you':
                raise ValueError('The name You is reserved for your own profile')
            if any(k != profile and v.casefold() == name.casefold() for k, v in profiles.items()):
                raise ValueError('Choose a distinct display name')
            store._write("""INSERT INTO mogi_profiles(id,name) VALUES (?,?)
                         ON CONFLICT(id) DO UPDATE SET name=excluded.name""", (profile, name))
        remaining = {(row['mode'], row['id']): row for row in current['sessions']}
        for change in data['changes']:
            if not isinstance(change, dict) or set(change) != {'mode', 'session_id', 'player_id'}:
                raise ValueError('Invalid session selection')
            mode, session, player = change['mode'], change['session_id'], change['player_id']
            row = remaining.pop((mode, session), None)
            if row is None:
                raise ValueError('Unknown or repeated session')
            if player is not None:
                choice = next((p for p in row['players'] if p['id'] == player), None)
                if not choice or choice['friend_profile_id'] not in (None, profile) or (
                        choice['is_friend'] if profile == 'you' else row['you_player_id'] == player):
                    raise ValueError('Choose an available player from this session')
            schema = schemas[mode]
            if profile == 'you':
                store._write(f'UPDATE {schema}.sessions SET you_player_id=? WHERE id=?', (player, session))
            else:
                store._write(f"""UPDATE {schema}.players SET is_friend=0, friend_profile_id=NULL
                             WHERE session_id=? AND friend_profile_id=?""", (session, profile))
                if player is not None:
                    store._write(f'UPDATE {schema}.players SET is_friend=1, friend_profile_id=? WHERE id=?',
                                 (profile, player))
        return {'profile_id': profile, **_catalog(store, schemas)}
