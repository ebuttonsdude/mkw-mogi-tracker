"""Cross-session Mogi statistics for You and friend profiles across both databases."""

from contextlib import closing
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mkw_tracker.mogi_stats import history_stats
from mkw_tracker.store import TrackerStore

PROFILES = {'you': 'Me', 'alex': 'Alex', 'bo': 'Bo', 'twin1': 'Twin', 'twin2': 'Twin'}


class CombinedHistoryStatsTests(unittest.TestCase):
    def setUp(self):
        self.store = self.enterContext(closing(TrackerStore(':memory:')))
        self.session = self.store.active_session()
        self.ids = [self.store.add_player(f'Player {i}')['id'] for i in range(12)]
        self.sub = self.store.add_player('Substitute')['id']
        store = self.store
        store.create_race('mA', 'Cup')
        store.submit_result('mA', self.ids)
        # You sit out the second Cup race; a substitute takes your place.
        store.create_race('mB', 'Cup')
        store.submit_result('mB', [self.sub] + self.ids[1:])
        second = store.create_session('Second', self.session['id'])
        second_ids = [store.add_player(f'Round {i}')['id'] for i in range(12)]
        store.set_you_player(second_ids[0], second['id'])
        self._mark(store, second_ids[1], 'alex', second['id'])
        self._mark(store, second_ids[2], 'bo', second['id'])
        store.create_race('mB2', 'Trail')
        store.submit_result('mB2', second_ids)
        third = store.create_session('Third', second['id'])
        store.load_session(self.session['folder_id'], third['id'])
        store.set_you_player(self.ids[0], self.session['id'])
        # One mapped player per profile per session; profiles aggregate across sessions.
        self._mark(store, self.ids[1], 'alex', self.session['id'])
        self._mark(store, self.ids[2], 'bo', self.session['id'])
        self._mark(store, self.ids[4], 'twin1', self.session['id'])
        self._mark(store, self.ids[5], 'twin2', self.session['id'])
        # An attached FFA database with its own roster, marks and courses.
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'ffa.sqlite3'
        with closing(TrackerStore(path, default_format='ffa')) as ffa:
            ffa_session = ffa.active_session()
            ffa_ids = [ffa.add_player(f'FFA {i}')['id'] for i in range(12)]
            ffa.set_you_player(ffa_ids[0], ffa_session['id'])
            self._mark(ffa, ffa_ids[1], 'alex', ffa_session['id'])
            self._mark(ffa, ffa_ids[2], 'bo', ffa_session['id'])
            ffa.set_friend(ffa_ids[3], True, ffa_session['id'])  # Legacy: no profile id.
            self.ffa_legacy_id = ffa_ids[3]
            ffa.create_race('fA', 'Cup')
            ffa.submit_result('fA', ffa_ids)
            ffa.create_race('fB', 'Trail')
            ffa.submit_result('fB', [ffa_ids[1], ffa_ids[0], ffa_ids[2], ffa_ids[3]] + ffa_ids[4:])
        self.store._db.execute('ATTACH DATABASE ? AS ffa', (str(path),))

    def _mark(self, store, player_id, profile, session_id):
        store.set_friend(player_id, True, session_id)
        # Commit the raw profile write; a bare UPDATE would leave a transaction open.
        with store._db:
            store._write('UPDATE players SET friend_profile_id=? WHERE id=?', (profile, player_id))

    def test_combined_formats_merge_profiles_courses_and_substitutions(self):
        stats = history_stats(self.store, {'mogi': 'main', 'ffa': 'ffa'}, PROFILES)
        legacy = f'ffa:{self.ffa_legacy_id}'
        self.assertEqual(stats['you_player_id'], 'you')
        self.assertEqual((stats['session_count'], stats['marked_session_count']), (4, 3))
        # You sit out mB; alex aggregates one roster row per session across both databases.
        self.assertEqual(stats['players'], [
            {'player_id': 'you', 'name': 'Me', 'race_count': 4, 'best_finish': 1,
             'average_finish': 1.25, 'podium_count': 4},
            {'player_id': 'alex', 'name': 'Alex', 'race_count': 5, 'best_finish': 1,
             'average_finish': 1.8, 'podium_count': 5},
            {'player_id': 'bo', 'name': 'Bo', 'race_count': 5, 'best_finish': 3,
             'average_finish': 3.0, 'podium_count': 5},
            {'player_id': legacy, 'name': 'FFA 3', 'race_count': 2, 'best_finish': 4,
             'average_finish': 4.0, 'podium_count': 0},
            # Duplicate display aliases stay separate identities.
            {'player_id': 'twin1', 'name': 'Twin', 'race_count': 2, 'best_finish': 5,
             'average_finish': 5.0, 'podium_count': 0},
            {'player_id': 'twin2', 'name': 'Twin', 'race_count': 2, 'best_finish': 6,
             'average_finish': 6.0, 'podium_count': 0}])
        self.assertEqual(stats['courses'], [
            {'course': 'Cup', 'race_count': 3, 'your_race_count': 2, 'your_average_finish': 1.0,
             'friend_finishes': {'alex': {'race_count': 3, 'average_finish': 2.0},
                                 'bo': {'race_count': 3, 'average_finish': 3.0},
                                 'twin1': {'race_count': 2, 'average_finish': 5.0},
                                 'twin2': {'race_count': 2, 'average_finish': 6.0},
                                 legacy: {'race_count': 1, 'average_finish': 4.0}}},
            {'course': 'Trail', 'race_count': 2, 'your_race_count': 2, 'your_average_finish': 1.5,
             'friend_finishes': {'alex': {'race_count': 2, 'average_finish': 1.5},
                                 'bo': {'race_count': 2, 'average_finish': 3.0},
                                 legacy: {'race_count': 1, 'average_finish': 4.0}}}])
        self.assertEqual(stats['friends'], [
            {'player_id': 'alex', 'name': 'Alex', 'race_count': 4, 'wins': 3, 'losses': 1,
             'your_average_finish': 1.25, 'friend_average_finish': 1.75,
             'courses': [{'course': 'Cup', 'race_count': 2, 'wins': 2, 'losses': 0,
                          'your_average_finish': 1.0, 'friend_average_finish': 2.0},
                         {'course': 'Trail', 'race_count': 2, 'wins': 1, 'losses': 1,
                          'your_average_finish': 1.5, 'friend_average_finish': 1.5}]},
            {'player_id': 'bo', 'name': 'Bo', 'race_count': 4, 'wins': 4, 'losses': 0,
             'your_average_finish': 1.25, 'friend_average_finish': 3.0,
             'courses': [{'course': 'Cup', 'race_count': 2, 'wins': 2, 'losses': 0,
                          'your_average_finish': 1.0, 'friend_average_finish': 3.0},
                         {'course': 'Trail', 'race_count': 2, 'wins': 2, 'losses': 0,
                          'your_average_finish': 1.5, 'friend_average_finish': 3.0}]},
            {'player_id': legacy, 'name': 'FFA 3', 'race_count': 2, 'wins': 2, 'losses': 0,
             'your_average_finish': 1.5, 'friend_average_finish': 4.0,
             'courses': [{'course': 'Cup', 'race_count': 1, 'wins': 1, 'losses': 0,
                          'your_average_finish': 1.0, 'friend_average_finish': 4.0},
                         {'course': 'Trail', 'race_count': 1, 'wins': 1, 'losses': 0,
                          'your_average_finish': 2.0, 'friend_average_finish': 4.0}]},
            {'player_id': 'twin1', 'name': 'Twin', 'race_count': 1, 'wins': 1, 'losses': 0,
             'your_average_finish': 1.0, 'friend_average_finish': 5.0,
             'courses': [{'course': 'Cup', 'race_count': 1, 'wins': 1, 'losses': 0,
                          'your_average_finish': 1.0, 'friend_average_finish': 5.0}]},
            {'player_id': 'twin2', 'name': 'Twin', 'race_count': 1, 'wins': 1, 'losses': 0,
             'your_average_finish': 1.0, 'friend_average_finish': 6.0,
             'courses': [{'course': 'Cup', 'race_count': 1, 'wins': 1, 'losses': 0,
                          'your_average_finish': 1.0, 'friend_average_finish': 6.0}]}])

    def test_pending_races_and_corrections_use_only_the_latest_confirmed_revision(self):
        store = self.store
        store.create_race('pending', 'Cup')  # Never confirmed; invisible everywhere.
        store.correct_result('mA', [self.ids[1], self.ids[0]] + self.ids[2:])  # Alex now first.
        stats = history_stats(store, {'mogi': 'main', 'ffa': 'ffa'}, PROFILES)
        # The pending race adds no room count; the correction replaces mA entirely.
        self.assertEqual([course['race_count'] for course in stats['courses']], [3, 2])
        players = {row['player_id']: row for row in stats['players']}
        self.assertAlmostEqual(players['you']['average_finish'], 1.5)  # Second on mA now.
        self.assertAlmostEqual(players['alex']['average_finish'], 1.6)  # 1+2+2+2+1 over five starts.
        alex = next(row for row in stats['friends'] if row['player_id'] == 'alex')
        self.assertEqual((alex['race_count'], alex['wins'], alex['losses']), (4, 2, 2))
        self.assertAlmostEqual(alex['your_average_finish'], 1.5)
        self.assertAlmostEqual(alex['friend_average_finish'], 1.5)

    def test_single_schema_scope(self):
        stats = history_stats(self.store, {'ffa': 'ffa'}, PROFILES)
        legacy = f'ffa:{self.ffa_legacy_id}'
        self.assertEqual((stats['session_count'], stats['marked_session_count']), (1, 1))
        self.assertEqual({row['player_id'] for row in stats['players']}, {'you', 'alex', 'bo', legacy})
        self.assertEqual(stats['courses'], [
            {'course': 'Cup', 'race_count': 1, 'your_race_count': 1, 'your_average_finish': 1.0,
             'friend_finishes': {'alex': {'race_count': 1, 'average_finish': 2.0},
                                 'bo': {'race_count': 1, 'average_finish': 3.0},
                                 legacy: {'race_count': 1, 'average_finish': 4.0}}},
            {'course': 'Trail', 'race_count': 1, 'your_race_count': 1, 'your_average_finish': 2.0,
             'friend_finishes': {'alex': {'race_count': 1, 'average_finish': 1.0},
                                 'bo': {'race_count': 1, 'average_finish': 3.0},
                                 legacy: {'race_count': 1, 'average_finish': 4.0}}}])
        alex = next(row for row in stats['friends'] if row['player_id'] == 'alex')
        self.assertEqual((alex['race_count'], alex['wins'], alex['losses']), (2, 1, 1))

    def test_query_count_does_not_grow_with_friends(self):
        with patch.object(self.store, '_rows', wraps=self.store._rows) as spy:
            history_stats(self.store, {'mogi': 'main', 'ffa': 'ffa'}, PROFILES)
        first = spy.call_count
        session = self.store.active_session()
        for index in (9, 10, 11):
            self.store.set_friend(self.ids[index], True, session['id'])
        with patch.object(self.store, '_rows', wraps=self.store._rows) as spy:
            history_stats(self.store, {'mogi': 'main', 'ffa': 'ffa'}, PROFILES)
        self.assertEqual(spy.call_count, first)

    def test_unknown_modes_and_schema_names_are_rejected(self):
        with self.assertRaises(ValueError):
            history_stats(self.store, {'mogi': 'main', 'bogus': 'ffa'}, PROFILES)
        with self.assertRaises(ValueError):
            history_stats(self.store, {'mogi': 'main; DROP TABLE sessions'}, PROFILES)


class UnmarkedHistoryStatsTests(unittest.TestCase):
    def test_unmarked_sessions_keep_room_counts_without_profiles(self):
        with closing(TrackerStore(':memory:')) as store:
            ids = [store.add_player(f'P{i}')['id'] for i in range(12)]
            store.create_race('r', 'Cup')
            store.submit_result('r', ids)
            stats = history_stats(store, {'mogi': 'main'}, {'you': 'Me'})
        self.assertIsNone(stats['you_player_id'])
        self.assertIsNone(stats['your_average_finish'])
        self.assertEqual((stats['session_count'], stats['marked_session_count']), (1, 0))
        self.assertEqual(stats['players'], [])
        self.assertEqual(stats['friends'], [])
        self.assertEqual(stats['courses'], [{'course': 'Cup', 'race_count': 1, 'your_race_count': 0,
                                             'your_average_finish': None, 'friend_finishes': {}}])

    def test_missing_profile_column_falls_back_to_legacy_ids(self):
        # An old preview database has no profile column; marks still aggregate.
        with closing(TrackerStore(':memory:')) as store:
            friend = store.add_player('Friend')['id']
            with store._db:
                store._write('ALTER TABLE players DROP COLUMN friend_profile_id')
                store._write('UPDATE players SET is_friend=1 WHERE id=?', (friend,))
            stats = history_stats(store, {'mogi': 'main'}, {})
        self.assertEqual([(row['player_id'], row['name']) for row in stats['friends']],
                         [(f'mogi:{friend}', 'Friend')])


class LegacyIdentityHistoryStatsTests(unittest.TestCase):
    def test_legacy_and_unknown_profiles_keep_distinct_identities(self):
        with closing(TrackerStore(':memory:')) as store:
            session = store.active_session()
            same_a = store.add_player('Same')['id']
            same_b = store.add_player('Same')['id']
            ghost = store.add_player('Ghost')['id']
            store.set_you_player(store.add_player('Operator')['id'], session['id'])
            for player in (same_a, same_b, ghost):
                store.set_friend(player, True, session['id'])
            with store._db:
                store._write('UPDATE players SET friend_profile_id=? WHERE id=?', ('ghost', ghost))
            second = store.create_session('Second', session['id'])
            same_c = store.add_player('Same')['id']
            store.set_friend(same_c, True, second['id'])
            store.load_session(session['folder_id'], second['id'])
            # No profiles supplied: You falls back to its default name.
            stats = history_stats(store, {'mogi': 'main'}, {})
        self.assertEqual(stats['you_player_id'], 'you')
        self.assertEqual(next(row for row in stats['players'] if row['player_id'] == 'you')['name'], 'You')
        # Equal names never merge; legacy marks keep mode-prefixed ids, unknown profiles keep roster names.
        self.assertEqual({row['player_id'] for row in stats['friends']},
                         {'mogi:' + same_a, 'mogi:' + same_b, 'mogi:' + same_c, 'ghost'})
        self.assertEqual({row['name'] for row in stats['friends']}, {'Same', 'Ghost'})
        ghost_row = next(row for row in stats['friends'] if row['player_id'] == 'ghost')
        self.assertEqual((ghost_row['race_count'], ghost_row['wins'], ghost_row['losses']), (0, 0, 0))
        self.assertIsNone(ghost_row['your_average_finish'])


if __name__ == '__main__':
    unittest.main()
