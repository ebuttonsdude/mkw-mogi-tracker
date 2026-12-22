"""Canonical course grouping and the operator's chronological course trends."""

from contextlib import closing
from pathlib import Path
import tempfile
import unittest

from mkw_tracker.courses import COURSES, course_key, stats_course
from mkw_tracker.mogi_stats import history_stats
from mkw_tracker.store import TrackerStore


class CanonicalCourseTests(unittest.TestCase):
    def test_exact_catalog_matches_ignore_cosmetic_variants(self):
        self.assertEqual(len(set(map(course_key, COURSES))), len(COURSES))
        for variant in ('SALTY SALTY SPEEDWAY', 'salty  salty speedway',
                        'Salty\u200bSalty Speedway.', 'Salty Salty Speedway\u200c'):
            self.assertEqual(stats_course(variant), 'Salty Salty Speedway')
        self.assertEqual(stats_course('sky high sundae'), 'Sky-High Sundae')
        self.assertEqual(stats_course('BOWSER\u2019S CASTLE'), "Bowser's Castle")
        self.assertEqual(stats_course('great ? block ruins'), 'Great ? Block Ruins')

    def test_digits_and_custom_names_stay_distinct(self):
        # Numbered variants are separate catalog entries; digits are never dropped.
        self.assertEqual(stats_course('salty salty speedway 2'), 'Salty Salty Speedway 2')
        self.assertNotEqual(stats_course('Salty Salty Speedway 2'), 'Salty Salty Speedway')
        self.assertEqual(stats_course('SNES MARIO CIRCUIT 1'), 'SNES Mario Circuit 1')
        # Custom names keep their own stable form and never merge into the catalog.
        self.assertEqual(stats_course('My  Custom\tTrack'), 'My Custom Track')
        self.assertEqual(stats_course('!!!'), '!!!')
        for custom in ('Unknown course: Salty Speedway', 'Unknown course: Salty Salty Speedway 2'):
            self.assertEqual(stats_course(custom), custom)


class SessionStatsTrendTests(unittest.TestCase):
    def setUp(self):
        self.store = self.enterContext(closing(TrackerStore(':memory:')))
        self.session = self.store.active_session()
        self.ids = [self.store.add_player(f'P{i}')['id'] for i in range(12)]
        self.sub = self.store.add_player('Sub')['id']

    def race(self, race_id, course, order=None, history_order=None):
        self.store.create_race(race_id, course)
        self.store.submit_result(race_id, order or self.ids)
        if history_order is not None:
            with self.store._db:
                self.store._write('UPDATE races SET history_order=? WHERE id=?', (history_order, race_id))

    def test_variants_merge_and_trends_follow_order_corrections_and_pending(self):
        store = self.store
        store.set_you_player(self.ids[0], self.session['id'])
        # Three distinct finishes make the saved order observable: without the
        # history_order sort the rowid order would give [3, 1, 2].
        self.race('a', 'Salty Salty Speedway',
                  [self.ids[1], self.ids[2], self.ids[0]] + self.ids[3:], history_order=3)
        self.race('b', 'SALTY SALTY SPEEDWAY', history_order=1)
        self.race('c', 'Salty\u200bSalty Speedway.', history_order=2)
        self.race('d', 'Salty Salty Speedway 2')
        store.create_race('pending', 'Salty Salty Speedway')  # Never confirmed.
        # You sit out the Sundae race; a substitute finishes first.
        self.race('e', 'Sky-High Sundae', [self.sub] + self.ids[1:])
        # The correction replaces your first place on 'c' with second.
        store.correct_result('c', [self.ids[1], self.ids[0]] + self.ids[2:])
        stats = store.session_stats()
        courses = {row['course']: row for row in stats['courses']}
        # Cosmetic variants group; the numbered course and the custom name stay separate;
        # the pending race adds nothing anywhere.
        self.assertEqual(courses['Salty Salty Speedway']['race_count'], 3)
        self.assertEqual(courses['Salty Salty Speedway']['your_race_count'], 3)
        self.assertEqual(courses['Salty Salty Speedway 2']['race_count'], 1)
        self.assertEqual(courses['Sky-High Sundae']['race_count'], 1)
        self.assertEqual(courses['Sky-High Sundae']['your_race_count'], 0)
        # Trends hold only your confirmed starts, oldest first by saved history_order,
        # with the correction replacing the earlier finish.
        self.assertEqual(stats['course_trends'], {
            'Salty Salty Speedway': [1, 2, 3],
            'Salty Salty Speedway 2': [1]})

    def test_unmarked_session_has_empty_trends_but_keeps_room_counts(self):
        self.race('a', 'Rainbow Road')
        stats = self.store.session_stats()
        self.assertEqual(stats['course_trends'], {})
        self.assertEqual(stats['courses'][0]['race_count'], 1)
        self.assertEqual(stats['courses'][0]['your_race_count'], 0)

    def test_trends_stay_in_the_loaded_session_after_clearing_you(self):
        store = self.store
        store.set_you_player(self.ids[0], self.session['id'])
        self.race('a', 'Cup')  # You first in the loaded session.
        second = store.create_session('Second', self.session['id'])
        second_ids = [store.add_player(f'Q{i}')['id'] for i in range(12)]
        store.set_you_player(second_ids[0], second['id'])
        store.create_race('b', 'Salty Salty Speedway')
        store.submit_result('b', [second_ids[1], second_ids[0]] + second_ids[2:])
        # Two marked sessions: the loaded one shows only its own finishes.
        self.assertEqual(store.session_stats()['course_trends'], {'Salty Salty Speedway': [2]})
        store.set_you_player(None, second['id'])
        # Clearing You empties the loaded trends while the other session stays marked.
        self.assertEqual(store.session_stats()['course_trends'], {})
        self.assertEqual(history_stats(store, {'mogi': 'main'}, {})['course_trends'], {'Cup': [1]})

    def test_friend_course_rows_group_variants(self):
        store = self.store
        session = self.session['id']
        me, friend = self.ids[0], self.ids[1]
        store.set_you_player(me, session)
        store.set_friend(friend, True, session)
        self.race('a', 'Rainbow Road')  # You first, friend second.
        self.race('b', 'RAINBOW ROAD', [self.ids[1], self.ids[0]] + self.ids[2:], history_order=2)
        stats = store.session_stats()
        self.assertEqual(stats['courses'][0]['friend_finishes'][friend],
                         {'race_count': 2, 'average_finish': 1.5})
        matchup = stats['friends'][0]
        # The independent finishes and the paired breakdown share one canonical course row.
        self.assertEqual(matchup['courses'], [{'course': 'Rainbow Road', 'race_count': 2,
                                               'wins': 1, 'losses': 1,
                                               'your_average_finish': 1.5,
                                               'friend_average_finish': 1.5}])


class MixedScopeTrendTests(unittest.TestCase):
    def setUp(self):
        self.store = self.enterContext(closing(TrackerStore(':memory:')))
        self.session = self.store.active_session()
        self.ids = [self.store.add_player(f'Player {i}')['id'] for i in range(12)]
        store = self.store
        store.create_race('m1', 'Cup')
        store.submit_result('m1', self.ids)
        second = store.create_session('Second', self.session['id'])
        self.second_ids = [store.add_player(f'Round {i}')['id'] for i in range(12)]
        self.sub_b = store.add_player('Sub B')['id']
        store.set_you_player(self.second_ids[0], second['id'])
        store.create_race('m2', 'Salty Salty Speedway')
        store.submit_result('m2', [self.second_ids[2], self.second_ids[1], self.second_ids[0]]
                                + self.second_ids[3:])
        # A lowercase variant with You substituted out: room count, no trend entry.
        store.create_race('m3', 'salty salty speedway')
        store.submit_result('m3', [self.sub_b] + self.second_ids[1:])
        third = store.create_session('Third', second['id'])
        store.load_session(self.session['folder_id'], third['id'])
        store.set_you_player(self.ids[0], self.session['id'])
        with store._db:
            store._write('UPDATE sessions SET started_at=? WHERE id=?',
                         ('2026-06-02T00:00:00', self.session['id']))
            store._write('UPDATE sessions SET started_at=? WHERE id=?',
                         ('2026-06-01T00:00:00', second['id']))
        # An attached FFA session whose started_at ties with the first Mogi session.
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'ffa.sqlite3'
        with closing(TrackerStore(path, default_format='ffa')) as ffa:
            ffa_session = ffa.active_session()
            ffa_ids = [ffa.add_player(f'FFA {i}')['id'] for i in range(12)]
            ffa.set_you_player(ffa_ids[0], ffa_session['id'])
            ffa.create_race('f1', 'Salty Salty Speedway')
            ffa.submit_result('f1', [ffa_ids[1], ffa_ids[0]] + ffa_ids[2:])
            with ffa._db:
                ffa._write('UPDATE sessions SET started_at=? WHERE id=?',
                           ('2026-06-02T00:00:00', ffa_session['id']))
        self.store._db.execute('ATTACH DATABASE ? AS ffa', (str(path),))

    def test_mixed_scope_trends_order_and_grouping(self):
        # The correction moves the older Salty Salty start to fourth.
        self.store.correct_result('m2', [self.second_ids[1], self.second_ids[2],
                                         self.second_ids[3], self.second_ids[0]]
                                  + self.second_ids[4:])
        stats = history_stats(self.store, {'mogi': 'main', 'ffa': 'ffa'}, {})
        # Oldest session first; the started_at tie resolves by mode ('ffa' before 'mogi').
        self.assertEqual(stats['course_trends'], {'Salty Salty Speedway': [4, 2], 'Cup': [1]})
        courses = {row['course']: row for row in stats['courses']}
        self.assertEqual(courses['Salty Salty Speedway']['race_count'], 3)  # m2, m3 variant, f1.
        self.assertEqual(courses['Cup']['race_count'], 1)

if __name__ == '__main__':
    unittest.main()
