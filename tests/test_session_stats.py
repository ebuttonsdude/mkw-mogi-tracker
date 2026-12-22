"""Confirmed Mogi placements and the folder-local You marker."""

from contextlib import closing
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from mkw_tracker.server import Application, make_server
from mkw_tracker.store import TrackerStore


class SessionStatsTests(unittest.TestCase):
    def setUp(self):
        self.store = self.enterContext(closing(TrackerStore(':memory:')))
        self.session = self.store.active_session()
        self.ids = [self.store.add_player(f'選手 {i}')['id'] for i in range(12)]

    def test_only_latest_placements_count_and_penalties_do_not_change_finishes(self):
        store = self.store
        store.create_race('pending', 'Not scored')
        self.assertEqual(store.session_stats(), {
            'session_id': self.session['id'], 'you_player_id': None, 'your_average_finish': None,
            'players': [], 'courses': [], 'friends': [], 'course_trends': {}})
        for race_id in ('a', 'b'):
            store.create_race(race_id, 'Rainbow Road')
            store.submit_result(race_id, self.ids)
        store.correct_result('a', self.ids[::-1])
        store.add_penalty('b', self.ids[0], 10)
        store.update_player(self.ids[1], '選手 0', None)  # Equal display names are not equal identities.
        store.delete_player(self.ids[-1])
        stats = store.session_stats()
        players = {p['player_id']: p for p in stats['players']}
        self.assertEqual(len(players), 12)
        self.assertEqual(players[self.ids[0]], {
            'player_id': self.ids[0], 'name': '選手 0', 'active': 1, 'race_count': 2,
            'best_finish': 1, 'average_finish': 6.5, 'podium_count': 1})
        self.assertEqual(players[self.ids[2]]['podium_count'], 1)
        self.assertEqual(players[self.ids[3]]['podium_count'], 0)
        self.assertEqual(players[self.ids[-1]]['active'], 0)
        self.assertEqual(stats['courses'], [{'course': 'Rainbow Road', 'race_count': 2,
                                             'your_race_count': 0, 'your_average_finish': None,
                                             'friend_finishes': {}}])
        store.update_race('b', 'Crown City')
        self.assertEqual(len(store.session_stats()['courses']), 2)
        store.delete_race('a')
        self.assertEqual(store.session_stats()['players'][0]['average_finish'], 1)
        self.assertEqual([c['course'] for c in store.session_stats()['courses']], ['Crown City'])

    def test_personal_average_uses_only_starts_and_follows_the_folder(self):
        store = self.store
        sub = store.add_player('Substitute')['id']
        store.set_you_player(sub, self.session['id'])
        self.assertIsNone(store.session_stats()['your_average_finish'])
        for race, order in [('a', self.ids), ('b', [sub] + self.ids[1:]), ('c', self.ids[:-1] + [sub])]:
            store.create_race(race, race)
            store.submit_result(race, order)
        stats = store.session_stats()
        self.assertEqual(stats['your_average_finish'], 6.5)
        self.assertEqual([c['your_average_finish'] for c in stats['courses']], [None, 1, 12])
        other = store.create_session('Next', self.session['id'])
        self.assertIsNone(other['you_player_id'])
        self.assertEqual(store.session_stats()['players'], [])
        self.assertEqual(store.session_stats()['courses'], [])
        with self.assertRaises(ValueError):
            store.set_you_player(sub, other['id'])
        replacement = store.add_player('Substitute')['id']
        store.set_you_player(replacement, other['id'])
        with self.assertRaisesRegex(ValueError, 'session changed'):
            store.set_you_player(None, self.session['id'])
        store.load_session(self.session['folder_id'], other['id'])
        self.assertEqual(store.session_stats(), stats)
        store.delete_player(sub)
        self.assertIsNone(store.active_session()['you_player_id'])
        with self.assertRaises(ValueError):
            store.set_you_player(sub, self.session['id'])
        self.assertEqual(store.load_session(other['folder_id'], self.session['id'])['you_player_id'], replacement)
        store.delete_folder(other['folder_id'])
        self.assertIsNone(store.active_session()['you_player_id'])

    def test_friends_compare_current_shared_finishes_by_course_and_id(self):
        store = self.store
        session = self.session['id']
        me, first, second = self.ids[:3]
        sub = store.add_player('Sub')['id']
        for friend in (first, second):
            store.update_player(friend, 'Same name', None)
            store.set_friend(friend, True, session)
        self.assertEqual([f['courses'] for f in store.session_stats()['friends']], [[], []])
        store.set_you_player(me, session)
        store.create_race('pending', 'A')
        for race, course, order in (
            ('a', 'A', self.ids), ('b', 'A', self.ids), ('c', 'B', [me, sub] + self.ids[2:]),
            ('d', 'B', [sub] + self.ids[1:]), ('e', 'A', [first, sub, me] + self.ids[3:]),
        ):
            store.create_race(race, course)
            store.submit_result(race, order)
        store.correct_result('b', [second, me, first] + self.ids[3:])
        store.add_penalty('a', me, 12)
        stats = store.session_stats()
        self.assertEqual(stats['courses'], [
            {'course': 'A', 'race_count': 3, 'your_race_count': 3, 'your_average_finish': 2,
             'friend_finishes': {first: {'race_count': 3, 'average_finish': 2},
                                 second: {'race_count': 2, 'average_finish': 2}}},
            {'course': 'B', 'race_count': 2, 'your_race_count': 1, 'your_average_finish': 1,
             'friend_finishes': {first: {'race_count': 1, 'average_finish': 2},
                                 second: {'race_count': 2, 'average_finish': 3}}}])
        friends = {f['player_id']: f for f in stats['friends']}
        self.assertEqual(friends[first], {
            'player_id': first, 'name': 'Same name', 'wins': 2, 'losses': 1, 'race_count': 3,
            'your_average_finish': 2, 'friend_average_finish': 2,
            'courses': [{'course': 'A', 'race_count': 3, 'wins': 2, 'losses': 1,
                         'your_average_finish': 2, 'friend_average_finish': 2}]})
        self.assertEqual(friends[second]['courses'], [
            {'course': 'A', 'race_count': 2, 'wins': 1, 'losses': 1,
             'your_average_finish': 1.5, 'friend_average_finish': 2},
            {'course': 'B', 'race_count': 1, 'wins': 1, 'losses': 0,
             'your_average_finish': 1, 'friend_average_finish': 3}])
        # Shared-start means across all courses, weighted by shared starts:
        # You 1+2+1 over three shared races; the friend 3+1+3 over the same three.
        self.assertAlmostEqual(friends[second]['your_average_finish'], 4 / 3)
        self.assertAlmostEqual(friends[second]['friend_average_finish'], 7 / 3)
        store.delete_race('b')
        self.assertEqual(store.session_stats()['friends'][0]['wins'], 1)
        store.set_you_player(first, session)
        self.assertFalse(store.get_player(first)['is_friend'])
        self.assertEqual([f['player_id'] for f in store.session_stats()['friends']], [second])
        store.delete_player(second)
        self.assertEqual(store.session_stats()['friends'], [])

    def test_friend_is_optional_and_local_to_the_roster(self):
        store = self.store
        friend = self.ids[0]
        self.assertFalse(store.get_player(friend)['is_friend'])
        store.set_friend(friend, True, self.session['id'])
        other = store.create_session('Other', self.session['id'])
        self.assertEqual(store.session_stats()['friends'], [])
        with self.assertRaises(ValueError):
            store.set_friend(friend, False, other['id'])
        store.load_session(self.session['folder_id'], other['id'])
        self.assertTrue(store.get_player(friend)['is_friend'])
        store.set_friend(friend, False, self.session['id'])
        self.assertEqual(store.session_stats()['friends'], [])

    def test_paired_means_never_replace_personal_averages(self):
        store = self.store
        session = self.session['id']
        alex, bo, third = self.ids[:3]
        sub = store.add_player('Sub')['id']
        store.set_friend(bo, True, session)
        store.set_you_player(alex, session)
        # One course for every race: Alex and Bo each start twice on it, but
        # only once together, so the paired mean describes a single start.
        store.create_race('shared', 'Cup')
        store.submit_result('shared', [alex, bo, third] + self.ids[3:])
        store.create_race('alex-solo', 'Cup')
        store.submit_result('alex-solo', [sub] + self.ids[2:] + [alex])
        store.create_race('bo-solo', 'Cup')
        store.submit_result('bo-solo', [bo] + self.ids[2:] + [sub])
        stats = store.session_stats()
        personal = {p['player_id']: p['average_finish'] for p in stats['players']}
        # Alex: 1st paired, 12th alone. Bo: 2nd paired, 1st alone. The personal
        # averages tell a different story than the single paired shared start.
        self.assertEqual(personal[alex], 6.5)
        self.assertEqual(personal[bo], 1.5)
        # The room raced three times on the one course; Alex and Bo each
        # started twice with their own independent per-course means.
        self.assertEqual(stats['courses'], [{'course': 'Cup', 'race_count': 3, 'your_race_count': 2,
                                             'your_average_finish': 6.5,
                                             'friend_finishes': {bo: {'race_count': 2, 'average_finish': 1.5}}}])
        friend = stats['friends'][0]
        self.assertEqual(friend['player_id'], bo)
        self.assertEqual(friend['race_count'], 1)
        self.assertEqual(friend['your_average_finish'], 1)
        self.assertEqual(friend['friend_average_finish'], 2)

    def test_shared_means_are_weighted_by_each_friends_own_starts(self):
        store = self.store
        session = self.session['id']
        me, frequent, occasional = self.ids[:3]
        sub = store.add_player('Sub')['id']
        sub_two = store.add_player('Sub two')['id']
        store.set_you_player(me, session)
        store.set_friend(frequent, True, session)
        store.set_friend(occasional, True, session)
        for race, course, order in (
            ('a', 'X', [me, frequent, occasional] + self.ids[3:]),
            ('b', 'X', [frequent, me, sub] + self.ids[3:]),
            ('c', 'Y', [me, sub, frequent] + self.ids[3:]),
            # 'd' excludes You and occasional, keeping shared counts and the
            # missing-friend course coverage intact.
            ('d', 'Y', [sub, frequent] + self.ids[3:] + [sub_two]),
        ):
            store.create_race(race, course)
            store.submit_result(race, order)
        friends = {f['player_id']: f for f in store.session_stats()['friends']}
        # Frequent shares a/b/c: You 1+2+1, friend 2+1+3. An unweighted mean of
        # the per-course pairs (1.25 / 2.25) would be wrong; starts weight it.
        self.assertEqual(friends[frequent]['race_count'], 3)
        self.assertAlmostEqual(friends[frequent]['your_average_finish'], 4 / 3)
        self.assertAlmostEqual(friends[frequent]['friend_average_finish'], 2)
        # Occasional shares only 'a'.
        self.assertEqual(friends[occasional]['race_count'], 1)
        self.assertEqual(friends[occasional]['your_average_finish'], 1)
        self.assertEqual(friends[occasional]['friend_average_finish'], 3)
        # Each friend's own starts appear per course, independent of the
        # pairing; a friend who never starts on a course is absent from it.
        courses = {c['course']: c for c in store.session_stats()['courses']}
        self.assertEqual(courses['X']['friend_finishes'],
                         {frequent: {'race_count': 2, 'average_finish': 1.5},
                          occasional: {'race_count': 1, 'average_finish': 3}})
        self.assertEqual(courses['Y']['friend_finishes'], {frequent: {'race_count': 2, 'average_finish': 2.5}})

    def test_friend_finishes_exist_without_you_and_nulls_stay_null(self):
        store = self.store
        session = self.session['id']
        friend = self.ids[0]
        store.set_friend(friend, True, session)
        store.create_race('a', 'A')
        store.submit_result('a', self.ids)
        stats = store.session_stats()
        self.assertIsNone(stats['you_player_id'])
        self.assertEqual(stats['courses'], [{'course': 'A', 'race_count': 1, 'your_race_count': 0,
                                             'your_average_finish': None,
                                             'friend_finishes': {friend: {'race_count': 1, 'average_finish': 1}}}])
        self.assertEqual(stats['friends'], [{'player_id': friend, 'name': '選手 0', 'race_count': 0,
                                             'wins': 0, 'losses': 0, 'courses': [],
                                             'your_average_finish': None, 'friend_average_finish': None}])
        # A sub operator never raced, so shared-start means stay null.
        store.set_you_player(store.add_player('Sub')['id'], session)
        stats = store.session_stats()
        self.assertIsNone(stats['friends'][0]['your_average_finish'])
        self.assertIsNone(stats['friends'][0]['friend_average_finish'])
        self.assertEqual(stats['friends'][0]['race_count'], 0)

    def test_old_scored_folder_starts_unset_and_set_and_clear_survive_restart(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'old.sqlite'
        with closing(TrackerStore(path)) as store:
            old = store.active_session()
            store.create_race('race', 'Course')
            store.review_result('race', [{'name': f'P{i}'} for i in range(12)])
            player = store.get_race('race')['placements'][2]['player_id']
            friend = store.get_race('race')['placements'][3]['player_id']
            other = store.create_session('Later', old['id'])
            store._write('ALTER TABLE sessions DROP COLUMN you_player_id')
            store._write('ALTER TABLE players DROP COLUMN is_friend')
        with closing(TrackerStore(path)) as store:
            self.assertIsNone(store.load_session(old['folder_id'], other['id'])['you_player_id'])
            self.assertFalse(store.get_player(friend)['is_friend'])
            store.set_friend(friend, True, old['id'])
            store.set_you_player(player, old['id'])
        with closing(TrackerStore(path)) as store:
            self.assertEqual(store.active_session()['you_player_id'], player)
            self.assertEqual(store.session_stats()['your_average_finish'], 3)
            self.assertEqual(store.session_stats()['friends'][0]['wins'], 1)
            store.set_friend(friend, False, old['id'])
            store.set_you_player(None, old['id'])
        with closing(TrackerStore(path)) as store:
            self.assertIsNone(store.active_session()['you_player_id'])
            self.assertIsNone(store.session_stats()['your_average_finish'])
            self.assertEqual(store.session_stats()['friends'], [])
            self.assertEqual(len(store.session_stats()['players']), 12)


class SessionStatsAPITests(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.app = self.enterContext(closing(Application(':memory:', root)))
        server = make_server(self.app, 0)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.base = f'http://127.0.0.1:{server.server_address[1]}/api/'

    def request(self, path, data=None, status=200):
        request = Request(self.base + path, data=json.dumps(data).encode() if data is not None else None,
                          method='PATCH' if data is not None else 'GET', headers={'Content-Type': 'application/json'})
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            self.assertEqual(response.status, status)
            return json.load(response)

    def test_bulk_profiles_require_current_rosters_mode_and_valid_scope(self):
        store = self.app.store
        player = store.add_player('Somebody')['id']
        session = store.active_session()['id']
        path = 'mogi/profiles'
        before = self.request(path)
        body = {'revision': before['revision'], 'name': 'Me', 'profile_id': 'you',
                'changes': [{'mode': 'mogi', 'session_id': session, 'player_id': player}]}
        for invalid in ({'extra': True}, {'changes': [{}]}, {'revision': 'old'},
                        {'profile_id': 'unknown'}, {'expected_tracker_mode': 'ffa'}):
            self.request(path, body | invalid, 400)
        self.assertEqual(self.request(path), before)
        self.assertEqual(self.request(path, body)['profiles'], {'you': 'Me'})
        self.request(path, body, 400)
        with patch.object(store, 'snapshot', side_effect=AssertionError('loaded history')):
            stats = self.request('session/stats?scope=all')
        self.assertEqual(stats['marked_session_count'], 1)
        for scope in ('ww', '', 'all&scope=teams'):
            self.request('session/stats?scope=' + scope, status=400)
        self.app.switch_tracker_mode('ww', session)
        self.request(path, status=400)
        self.request('session/stats?scope=all', status=400)
        self.request(path, body | {'expected_tracker_mode': 'ww'}, 400)

    def test_cosmetic_course_variants_share_one_trend_without_rewriting_history(self):
        store = self.app.store
        session = store.active_session()['id']
        ids = [store.add_player(f'P{i}')['id'] for i in range(12)]
        store.set_you_player(ids[0], session)
        store.set_friend(ids[1], True, session)
        course = 'Salty Salty Speedway'
        variant = 'Salty  Salty Speedway'
        for i in range(57):
            store.create_race(str(i), course)
            store.submit_result(str(i), ids)
        store.create_race('variant', variant)
        store.submit_result('variant', ids[::-1])
        store.create_race('sequel', course + ' 2')
        store.submit_result('sequel', ids)
        for path in ('session/stats', 'session/stats?scope=all', 'session/stats?scope=teams'):
            stats = self.request(path)
            self.assertEqual([(c['course'], c['race_count']) for c in stats['courses']],
                             [(course, 58), (course + ' 2', 1)])
            self.assertEqual(stats['course_trends'], {course: [1] * 57 + [12], course + ' 2': [1]})
            self.assertAlmostEqual(stats['courses'][0]['your_average_finish'], 69 / 58)
            self.assertEqual(stats['courses'][0]['friend_finishes'][ids[1] if path == 'session/stats'
                                                                   else 'mogi:' + ids[1]]['race_count'], 58)
            self.assertEqual(stats['friends'][0]['courses'][0]['race_count'], 58)
        self.assertEqual(store.get_race('variant')['course'], variant)

    def test_course_rename_uses_exact_saved_names_and_rejects_stale_or_wrong_mode(self):
        store = self.app.store
        folder = store.active_session()['id']
        names = ['Unknown course: DK Pass', 'Unknown course: DK  Pass', 'Unknown course: DK Pass 2']
        for i, name in enumerate(names):
            store.create_race(str(i), name)
        path = 'mogi/courses'
        catalog = self.request(path)
        self.assertEqual({r['course'] for r in catalog['courses']}, set(names))
        self.assertIn('DK Pass', catalog['suggestions'])
        row = next(c for c in catalog['courses'] if c['course'] == names[0])
        body = {'source': row['course'], 'target': 'DK Pass', 'revision': row['revision']}
        self.request(path, body | {'expected_tracker_mode': 'ffa'}, 400)
        self.request(path, body | {'source': names[1]}, 400)
        self.request(path, body | {'target': ''}, 400)
        store.create_race('new', names[0])
        self.request(path, body, 400)
        self.assertEqual(store.get_race('0')['course'], names[0])
        latest = next(c for c in self.request(path)['courses'] if c['course'] == names[0])
        result = self.request(path, body | {'revision': latest['revision']})
        self.assertEqual(result['renamed'], 2)
        self.assertEqual([store.get_race(str(i))['course'] for i in range(3)], ['DK Pass', *names[1:]])
        self.app.switch_tracker_mode('ww', folder)
        self.request(path, status=400)
        self.request(path, body | {'expected_tracker_mode': 'ww'}, 400)

    def test_read_only_stats_and_guarded_marker(self):
        store = self.app.store
        store.create_race('r', 'Crown City')
        store.review_result('r', [{'name': f'P{i}'} for i in range(12)])
        player = store.get_race('r')['placements'][1]['player_id']
        body = {'player_id': player, 'expected_session_id': store.active_session()['id']}
        self.assertEqual(self.request('session/you', body)['you_player_id'], player)
        self.request('session/stats', {}, 404)
        self.request('session/you', {'expected_session_id': body['expected_session_id']}, 400)
        self.request('session/you', body | {'player_id': None, 'expected_session_id': 'stale'}, 400)
        self.request('session/you', body | {'expected_tracker_mode': 'ffa'}, 400)
        before = store._db.total_changes
        with patch.object(store, 'snapshot', side_effect=AssertionError('loaded history')):
            stats = self.request('session/stats')
        self.assertEqual(store._db.total_changes, before)
        self.assertEqual(stats['your_average_finish'], 2)
        self.assertEqual(stats['courses'][0]['race_count'], 1)
        self.assertEqual(self.request('state')['session']['you_player_id'], player)
        self.request('session/you', body | {'player_id': None})
        self.assertIsNone(self.request('session/stats')['your_average_finish'])
        self.app.switch_tracker_mode('ww', body['expected_session_id'])
        self.request('session/stats', status=400)
        self.request('session/you', {'expected_tracker_mode': 'ww', 'player_id': None,
                                     'expected_session_id': self.app.store.active_session()['id']}, 400)

    def test_friend_api_rejects_self_invalid_flags_and_stale_writes(self):
        store = self.app.store
        session = store.active_session()['id']
        me = store.add_player('Me')['id']
        friend = store.add_player('Friend')['id']
        store.set_you_player(me, session)
        body = {'player_id': friend, 'expected_session_id': session, 'is_friend': True}
        for invalid in ({'player_id': me}, {'expected_session_id': 'old'}, {'expected_tracker_mode': 'ffa'},
                        {'is_friend': 1}, {'is_friend': 'false'}, {'is_friend': None}):
            self.request('session/friend', body | invalid, 400)
        self.assertEqual(self.request('session/stats')['friends'], [])
        self.assertTrue(self.request('session/friend', body)['is_friend'])
        self.assertEqual(self.request('session/stats')['friends'][0]['player_id'], friend)
        self.assertNotIn('is_friend', self.request('overlay')['players'][0])
        self.request('session/friend', body | {'is_friend': False})
        self.assertEqual(self.request('session/stats')['friends'], [])

    def test_marker_and_friend_writes_reject_unknown_and_missing_fields(self):
        store = self.app.store
        session = store.active_session()['id']
        me = store.add_player('Me')['id']
        friend = store.add_player('Friend')['id']
        you_body = {'player_id': me, 'expected_session_id': session}
        friend_body = {'player_id': friend, 'is_friend': True, 'expected_session_id': session}
        self.request('session/you', you_body | {'extra': 1}, 400)
        self.request('session/friend', friend_body | {'extra': 1}, 400)
        for missing in ('player_id', 'is_friend', 'expected_session_id'):
            self.request('session/friend', {k: v for k, v in friend_body.items() if k != missing}, 400)
        for missing in ('player_id', 'expected_session_id'):
            self.request('session/you', {k: v for k, v in you_body.items() if k != missing}, 400)
        # None of the rejected writes changed anything.
        stats = self.request('session/stats')
        self.assertIsNone(stats['you_player_id'])
        self.assertEqual(stats['friends'], [])
        self.request('session/you', you_body)
        self.request('session/friend', friend_body)
        stats = self.request('session/stats')
        self.assertEqual(stats['you_player_id'], me)
        self.assertEqual([f['player_id'] for f in stats['friends']], [friend])

    def test_clear_after_a_real_folder_switch_rejects_the_stale_session(self):
        store = self.app.store
        old = store.active_session()['id']
        operator = store.add_player('Operator')['id']
        self.request('session/you', {'player_id': operator, 'expected_session_id': old})
        other = store.create_session('Next', old)
        self.assertEqual(store.active_session()['id'], other['id'])
        replacement = store.add_player('New operator')['id']
        self.request('session/you', {'player_id': replacement, 'expected_session_id': other['id']})
        # The stale clear targets the previous folder and must not touch B's
        # marker, which is already selected in the new session.
        self.request('session/you', {'player_id': None, 'expected_session_id': old}, 400)
        stats = self.request('session/stats')
        self.assertEqual(stats['session_id'], other['id'])
        self.assertEqual(stats['you_player_id'], replacement)
        self.request('session/you', {'player_id': None, 'expected_session_id': other['id']})
        self.assertIsNone(self.request('session/stats')['you_player_id'])

    def test_all_overlay_sources_follow_current_team_without_replacing_preferences(self):
        app = self.app
        store = app.store
        first, second = [store.create_team(t)['id'] for t in ('A', 'B')]
        app.update_settings({'overlay': {'highlight_team_id': first}})
        app.overlay_profiles.create('another', 'Another', app.settings)
        player = store.add_player('Operator')['id']
        session = store.active_session()['id']
        store.set_you_player(player, session)
        for team in (None, second, first):
            store.update_player(player, 'Renamed', team)
            for source in ('default', 'another'):
                settings = app.overlay_snapshot(profile=source)['settings']
                self.assertEqual(settings['highlight_team_id'], team)
                self.assertEqual(settings['highlight_player_id'], player)
        store.set_you_player(None, session)
        self.assertEqual(self.request('overlay')['settings']['highlight_team_id'], first)
        self.assertIsNone(self.request('overlay')['settings']['highlight_player_id'])
        app.switch_tracker_mode('ffa', session)
        ffa = app.store.active_session()['id']
        manual, you = [app.store.add_player(name)['id'] for name in ('Other', 'Operator')]
        app.update_settings({'overlay': {'highlight_player_id': manual}})
        body = {'expected_tracker_mode': 'ffa', 'expected_session_id': ffa, 'player_id': you}
        self.request('session/you', body)
        self.assertEqual(self.request('overlay')['settings']['highlight_player_id'], you)
        self.assertEqual(app.settings['overlay']['highlight_player_id'], manual)
        self.request('session/you', body | {'player_id': None})
        self.assertEqual(self.request('overlay')['settings']['highlight_player_id'], manual)
