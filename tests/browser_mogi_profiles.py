"""Chromium: review all Mogi sessions, save profiles, and compare both modes."""
from pathlib import Path
import tempfile
import threading

from mkw_tracker.server import Application, make_server


def main():
    from playwright.sync_api import expect, sync_playwright

    with tempfile.TemporaryDirectory() as root:
        app = Application(Path(root) / 'scores.sqlite', root)
        teams = app.store

        def race(store, key, names):
            players = [store.add_player(n)['id'] for n in names + [f'P{i}' for i in range(12 - len(names))]]
            store.create_race(key, 'Rainbow Road')
            store.submit_result(key, players)
            return players

        first = teams.active_session()
        one = race(teams, 'one', ['★ AViD', 'happy A', 'Sam'])
        second = teams.create_session('Another room', first['id'])
        two = race(teams, 'two', ['Happy B', 'avid B', 'AVID C'])
        app.switch_tracker_mode('ffa', second['id'])
        ffa = app.store
        last = ffa.active_session()
        three = race(ffa, 'three', ['Sam', 'ハッピー', 'Avid'])
        server = make_server(app, 0)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        errors = []
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                page = browser.new_page(viewport={'width': 1280, 'height': 960})
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.goto(f'http://127.0.0.1:{server.server_address[1]}')
                page.locator('#auto-refresh').uncheck()
                page.locator('#tab-statistics').click()
                expect(page.locator('#stats-summary')).to_contain_text('0 of 3 sessions')
                page.locator('#manage-profiles').click()
                rows = page.locator('.profile-row')
                expect(rows).to_have_count(3)
                person = page.locator('#profile-person')
                search = page.locator('#profile-search')
                name = page.locator('#profile-name')

                def save():
                    with page.expect_response(lambda r: r.url.endswith('/api/mogi/profiles')
                                              and r.request.method == 'PATCH') as pending:
                        page.locator('#profile-save').click()
                    assert pending.value.ok, pending.value.text()
                    expect(page.locator('#profile-status')).to_have_text('Selections saved.')
                    expect(person).to_be_enabled()

                name.fill('Avid ☆')
                search.fill('avid')
                expect(rows.nth(0).locator('select')).to_have_value(three[2])
                expect(rows.nth(1)).to_contain_text('Multiple matches')
                expect(rows.nth(1).locator('select')).to_have_value('')
                expect(rows.nth(2).locator('select')).to_have_value(one[0])
                assert ffa.active_session()['you_player_id'] is None
                rows.nth(1).locator('select').select_option(two[1])
                search.fill('AVID')
                expect(rows.nth(1).locator('select')).to_have_value(two[1])
                save()
                assert ffa.active_session()['you_player_id'] == three[2]
                assert teams.active_session()['id'] == second['id']
                person.select_option('new')
                name.fill('Happy')
                search.fill('happy')
                page.locator('#profile-review').check()
                expect(page.locator('.profile-row:visible')).to_have_count(2)
                page.locator('#profile-review').uncheck()
                rows.first.locator('select').select_option(three[1])
                save()
                person.select_option('new')
                name.fill('Samuel')
                search.fill('sam')
                save()
                expect(person.locator('option')).to_have_count(4)
                page.set_viewport_size({'width': 360, 'height': 800})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.locator('#tab-statistics').click()
                expect(page.locator('#stats-players .is-you')).to_contain_text('Avid ☆')
                expect(page.locator('#stats-players')).not_to_contain_text('Archived')
                expect(page.locator('#stats-you')).to_contain_text('2.00 · 3 starts')
                expect(page.locator('#friend-matchups summary').first).to_contain_text('1 W · 2 L')
                page.locator('#compare-courses').check()
                expect(page.locator('#stats-courses th button:first-child')).to_have_text(['Course', 'You', 'Happy', 'Samuel'])
                expect(page.locator('#stats-courses small')).to_have_text(['3 starts', '3 starts', '2 starts'])
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                scope = page.locator('#mogi-stats-scope')
                scope.select_option('teams')
                expect(page.locator('#stats-you')).to_contain_text('1.50 · 2 starts')
                scope.select_option('ffa')
                expect(page.locator('#stats-you')).to_contain_text('3.00 · 1 start')
                assert app.tracker_mode == 'ffa' and ffa.active_session()['id'] == last['id']
                page.locator('#manage-profiles').click()
                expect(person).to_be_enabled()
                person.select_option(label='Friend · Samuel')
                page.once('dialog', lambda dialog: dialog.accept())
                page.locator('#profile-remove').click()
                expect(page.locator('#profile-status')).to_have_text('Friend removed.')
                expect(person.locator('option')).to_have_count(3)
                assert not ffa.get_player(three[0])['is_friend']
                assert ffa.get_player(three[1])['is_friend']
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
            app.close()
    print('Mogi cross-session marking and statistics passed.')


if __name__ == '__main__':
    main()
