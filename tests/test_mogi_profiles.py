"""Cross-mode profile edits must never switch the loaded session or guess identities."""
from contextlib import closing
from pathlib import Path
import tempfile
import unittest

from mkw_tracker.server import Application
from mkw_tracker.store import TrackerStore
from mkw_tracker.mogi_profiles import catalog, save_profile, statistics
from mkw_tracker.transfers import collect


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.app = self.enterContext(closing(Application(self.root / 'tracker.sqlite3', self.root)))
        self.teams = self.app.store
        self.first = self.teams.active_session()['id']
        self.first_folder = self.teams.active_session()['folder_id']
        self.me = self.teams.add_player('xAVid')['id']
        self.pal = self.teams.add_player('Andy')['id']
        self.other = self.teams.create_session('Later', self.first)['id']
        self.sub = self.teams.add_player('Andy')['id']
        self.app.switch_tracker_mode('ffa', self.other)
        self.ffa = self.app.store
        self.last = self.ffa.active_session()['id']
        self.alias = self.ffa.add_player('別名')['id']
        self.friend = self.ffa.add_player('Happy')['id']

    def save(self, profile_id, name, *changes, revision=None):
        return save_profile(self.app, {
            'profile_id': profile_id, 'name': name,
            'revision': revision or catalog(self.app)['revision'],
            'changes': [dict(mode=mode, session_id=session, player_id=player)
                        for mode, session, player in changes],
        })['profile_id']

    def test_bulk_mark_both_modes_without_loading_and_reopen(self):
        self.teams.set_friend(self.sub, True, self.other)
        self.save('you', 'Avid', ('mogi', self.first, self.me), ('ffa', self.last, self.alias))
        pal = self.save(None, 'Happy ☆', ('mogi', self.first, self.pal),
                        ('mogi', self.other, self.sub), ('ffa', self.last, self.friend))
        self.save(pal, 'Friend ☆')
        self.assertEqual(self.teams.active_session()['id'], self.other)
        self.assertEqual(self.app.tracker_mode, 'ffa')
        self.assertEqual(self.ffa.active_session()['you_player_id'], self.alias)
        self.assertEqual(self.ffa.get_player(self.friend)['name'], 'Happy')
        self.assertEqual(self.teams.get_player(self.sub)['friend_profile_id'], pal)
        self.assertNotIn('friend_profile_id', collect(self.teams)['players'][0])
        with closing(Application(self.root / 'tracker.sqlite3', self.root)) as app:
            data = catalog(app)
            self.assertEqual(data['profiles'], {'you': 'Avid', pal: 'Friend ☆'})
            self.assertEqual(len(data['sessions']), 3)
            self.assertEqual(statistics(app, 'all')['marked_session_count'], 2)
            self.assertEqual(statistics(app, 'ffa')['marked_session_count'], 1)
            self.assertEqual(statistics(app, 'teams')['session_count'], 2)
        self.save(pal, 'Friend ☆', ('ffa', self.last, None))
        self.assertFalse(self.ffa.get_player(self.friend)['is_friend'])
        self.assertTrue(self.teams.get_player(self.sub)['is_friend'])

    def test_invalid_changes_roll_back_and_stale_roster_is_rejected(self):
        before = catalog(self.app)
        for invalid in [('ffa', self.last, self.me), ('mogi', self.other, self.me),
                        ('mogi', self.first, self.pal), ('ww', self.last, self.alias)]:
            with self.assertRaises(ValueError):
                self.save('you', 'Me', ('mogi', self.first, self.me), invalid)
            self.assertEqual(catalog(self.app), before)
        self.ffa.update_player(self.alias, 'Renamed', None)
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.save('you', 'Me', ('ffa', self.last, self.alias), revision=before['revision'])
        self.assertIsNone(self.ffa.active_session()['you_player_id'])
        self.ffa.delete_player(self.alias)
        with self.assertRaises(ValueError):
            self.save('you', 'Me', ('ffa', self.last, self.alias))

    def test_distinct_friends_no_stealing_and_standings_unlinks(self):
        a = self.save(None, 'One', ('ffa', self.last, self.friend))
        b = self.save(None, 'Two', ('ffa', self.last, self.alias))
        for profile in ('you', a, None):
            with self.assertRaises(ValueError):
                self.save(profile, 'Taken', ('ffa', self.last, self.alias))
        self.assertEqual(self.ffa.get_player(self.friend)['friend_profile_id'], a)
        self.assertEqual(self.ffa.get_player(self.alias)['friend_profile_id'], b)
        self.ffa.set_friend(self.friend, False, self.last)
        self.ffa.set_friend(self.friend, True, self.last)
        self.assertIsNone(self.ffa.get_player(self.friend)['friend_profile_id'])
        self.ffa.set_you_player(self.alias, self.last)
        self.assertIsNone(self.ffa.get_player(self.alias)['friend_profile_id'])
        with self.assertRaises(ValueError):
            self.save(b, 'Two', ('ffa', self.last, self.alias))

    def test_removing_profile_unmarks_only_its_own_players_across_modes(self):
        a = self.save(None, 'One', ('mogi', self.first, self.pal), ('ffa', self.last, self.friend))
        b = self.save(None, 'Two', ('ffa', self.last, self.alias))
        with self.assertRaises(ValueError):
            self.save(b, 'ONE')
        for invalid in ('yOu', None):
            with self.assertRaises(ValueError):
                self.save(a, invalid)
        save_profile(self.app, {'profile_id': a, 'remove': True, 'revision': catalog(self.app)['revision']})
        self.assertEqual(catalog(self.app)['profiles'], {b: 'Two'})
        self.assertFalse(self.ffa.get_player(self.friend)['is_friend'])
        self.assertTrue(self.ffa.get_player(self.alias)['is_friend'])
        self.teams.load_session(self.first_folder, self.other)
        self.assertFalse(self.teams.get_player(self.pal)['is_friend'])

    def test_absent_ffa_stays_absent_and_old_ffa_is_upgraded(self):
        path = self.root / 'fresh'
        with closing(Application(':memory:', path)) as app:
            self.assertEqual(statistics(app, 'ffa')['session_count'], 0)
            self.assertFalse((path / 'ffa/tracker.sqlite3').exists())
            (path / 'ffa').mkdir(parents=True, exist_ok=True)
            with closing(TrackerStore(path / 'ffa/tracker.sqlite3', default_format='ffa')) as store:
                store.add_player('Legacy')
                store._write('ALTER TABLE players DROP COLUMN friend_profile_id')
            self.assertEqual(statistics(app, 'ffa')['session_count'], 1)
            self.assertNotIn('ffa', app._contexts)

    def test_many_markers_do_not_need_one_bind_per_identity(self):
        import sqlite3
        self.save('you', 'You', ('mogi', self.first, self.me), ('ffa', self.last, self.alias))
        self.save(None, 'One', ('mogi', self.first, self.pal), ('ffa', self.last, self.friend))
        self.teams._db.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 4)
        self.assertEqual(statistics(self.app, 'all')['marked_session_count'], 2)
