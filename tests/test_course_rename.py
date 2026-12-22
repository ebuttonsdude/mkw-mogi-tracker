"""Exact course rename across the Teams and FFA databases."""

from contextlib import closing
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mkw_tracker.mogi_profiles import course_catalog, rename_course
from mkw_tracker.server import Application

SALTY = 'Salty Salty Speedway'


class CourseRenameTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.app = self.enterContext(closing(Application(self.root / 'tracker.sqlite3', self.root)))
        self.teams = self.app.store
        session = self.teams.active_session()
        self.ids = [self.teams.add_player(f'P{i}')['id'] for i in range(12)]
        # Confirmed, pending and an exact-case distinct Teams title.
        self.teams.create_race('t1', SALTY)
        self.teams.submit_result('t1', self.ids)
        self.teams.create_race('t2', SALTY)
        self.teams.create_race('t3', 'salty salty speedway')
        # An FFA database with a confirmed race on the same title and a pending other.
        self.app.switch_tracker_mode('ffa', session['id'])
        ffa = self.app.store
        self.ffa_session = ffa.active_session()['id']
        ffa_ids = [ffa.add_player(f'F{i}')['id'] for i in range(12)]
        ffa.create_race('f1', SALTY)
        ffa.submit_result('f1', ffa_ids)
        ffa.create_race('f2', 'Boo Cinema')

    def revision(self, course):
        return next(row for row in course_catalog(self.app)['courses'] if row['course'] == course)['revision']

    def courses(self):
        return {row['course']: row for row in course_catalog(self.app)['courses']}

    def test_catalog_counts_include_pending_and_sort(self):
        data = course_catalog(self.app)
        self.assertEqual([row['course'] for row in data['courses']],
                         sorted(row['course'] for row in data['courses']))
        salty = self.courses()[SALTY]
        # Two Teams races (one pending), one confirmed FFA race.
        self.assertEqual((salty['teams'], salty['ffa'], salty['pending']), (2, 1, 1))
        self.assertEqual(self.courses()['salty salty speedway'],
                         {'course': 'salty salty speedway', 'teams': 1, 'ffa': 0, 'pending': 1,
                          'revision': self.revision('salty salty speedway')})
        self.assertEqual(self.courses()['Boo Cinema'],
                         {'course': 'Boo Cinema', 'teams': 0, 'ffa': 1, 'pending': 1,
                          'revision': self.revision('Boo Cinema')})

    def test_rename_updates_both_databases_pending_included(self):
        result = rename_course(self.app, {'source': SALTY, 'target': 'Speedway Cup',
                                          'revision': self.revision(SALTY)})
        self.assertEqual(result, {'source': SALTY, 'target': 'Speedway Cup', 'renamed': 3})
        after = self.courses()
        self.assertEqual((after['Speedway Cup']['teams'], after['Speedway Cup']['ffa'],
                          after['Speedway Cup']['pending']), (2, 1, 1))
        # The exact-case variant is a different title and stays untouched.
        self.assertEqual(after['salty salty speedway']['teams'], 1)
        self.assertNotIn(SALTY, after)

    def test_source_requires_an_exact_raw_title(self):
        revision = self.revision(SALTY)
        for source in ('SALTY SALTY SPEEDWAY', 'Salty  Salty Speedway',
                       'Salty Salty Speedway ', 'Salty Salty Speedways', 'Missing Course'):
            with self.assertRaises(ValueError):
                rename_course(self.app, {'source': source, 'target': 'New', 'revision': revision})
        self.assertEqual(self.courses()[SALTY]['teams'], 2)
        # An exact lowercase title is its own source and renames alone.
        result = rename_course(self.app, {'source': 'salty salty speedway', 'target': 'Lower Cup',
                                          'revision': self.revision('salty salty speedway')})
        self.assertEqual(result['renamed'], 1)
        self.assertEqual(self.courses()['Lower Cup']['teams'], 1)

    def test_noop_and_invalid_requests_change_nothing(self):
        revision = self.revision(SALTY)
        for data in ({'source': SALTY, 'target': SALTY, 'revision': revision},
                     {'source': SALTY, 'target': '   ', 'revision': revision},
                     {'source': SALTY, 'target': 'x' * 201, 'revision': revision},
                     {'source': None, 'target': 'New', 'revision': revision},
                     {'source': SALTY, 'target': 'New'},
                     {'source': SALTY, 'target': 'New', 'revision': revision, 'extra': 1}):
            with self.assertRaises(ValueError):
                rename_course(self.app, data)
        after = self.courses()
        self.assertEqual((after[SALTY]['teams'], after[SALTY]['ffa'], after[SALTY]['pending']), (2, 1, 1))
        self.assertEqual(after['salty salty speedway']['teams'], 1)

    def test_stale_revision_rejects_same_count_replacements_and_corrections(self):
        stale = self.revision(SALTY)
        # Replace a pending race with a new one on the same title: same count, new race.
        self.teams.delete_race('t2')
        self.teams.create_race('t2b', SALTY)
        replaced = self.revision(SALTY)
        self.assertEqual(self.courses()[SALTY]['teams'], 2)  # Same count as before.
        self.assertNotEqual(replaced, stale)
        with self.assertRaises(ValueError):
            rename_course(self.app, {'source': SALTY, 'target': 'New', 'revision': stale})
        # A correction changes the confirmation state without changing counts,
        # invalidating the revision captured before it.
        self.teams.correct_result('t1', self.ids[::-1])
        self.assertEqual(self.courses()[SALTY]['teams'], 2)
        with self.assertRaises(ValueError):
            rename_course(self.app, {'source': SALTY, 'target': 'New', 'revision': replaced})
        # The current revision still renames everything in both databases.
        result = rename_course(self.app, {'source': SALTY, 'target': 'New',
                                          'revision': self.revision(SALTY)})
        self.assertEqual(result['renamed'], 3)
        self.assertEqual(self.courses()['New']['pending'], 1)

    def test_failed_ffa_update_rolls_back_both_databases(self):
        original = self.teams._write

        def fail_ffa(sql, values=()):
            if 'ffa.races' in sql:
                raise RuntimeError('injected failure')
            return original(sql, values)

        # The Teams UPDATE succeeds first; the FFA UPDATE fails mid-transaction.
        with patch.object(self.teams, '_write', side_effect=fail_ffa):
            with self.assertRaises(RuntimeError):
                rename_course(self.app, {'source': SALTY, 'target': 'Speedway Cup',
                                         'revision': self.revision(SALTY)})
        after = self.courses()
        self.assertEqual((after[SALTY]['teams'], after[SALTY]['ffa'], after[SALTY]['pending']), (2, 1, 1))
        self.assertNotIn('Speedway Cup', after)
        # The FFA database itself is unchanged too.
        self.assertEqual(self.app.store._rows('SELECT course FROM races WHERE id=?', ('f1',)),
                         [{'course': SALTY}])

    def test_rename_touches_only_the_course_column(self):
        races = ('SELECT id, revision, history_order, created_at, recording_id, offset_ms, '
                 'folder_id, auto_confirmed FROM races ORDER BY rowid')
        placements = 'SELECT race_id, revision, player_id, position FROM placements ORDER BY race_id, revision'
        ffa = self.app.store  # The current mode's FFA database.
        before = (self.teams._rows(races), self.teams._rows(placements),
                  ffa._rows(races), ffa._rows(placements))
        rename_course(self.app, {'source': SALTY, 'target': 'Speedway Cup',
                                 'revision': self.revision(SALTY)})
        after = (self.teams._rows(races), self.teams._rows(placements),
                 ffa._rows(races), ffa._rows(placements))
        self.assertEqual(before, after)

    def test_ww_mode_is_rejected(self):
        revision = self.revision(SALTY)
        self.app.switch_tracker_mode('ww', self.ffa_session)
        with self.assertRaises(ValueError):
            course_catalog(self.app)
        with self.assertRaises(ValueError):
            rename_course(self.app, {'source': SALTY, 'target': 'New',
                                     'revision': revision})


if __name__ == '__main__':
    unittest.main()
