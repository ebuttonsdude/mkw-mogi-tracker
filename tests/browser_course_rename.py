"""Chromium: exact cross-mode course fixes and sample-adjusted course ordering."""
from pathlib import Path
import tempfile
import threading

from mkw_tracker.server import Application, make_server


def main():
    from playwright.sync_api import expect, sync_playwright

    with tempfile.TemporaryDirectory() as root:
        app = Application(Path(root) / 'tracker.sqlite3', root)
        teams = app.store
        session = teams.active_session()['id']
        players = [teams.add_player(f'P{i}')['id'] for i in range(12)]
        teams.set_you_player(players[0], session)
        # Four wins should not rank yet. A sustained 3rd beats five 2nds
        # after adjusting both against the same 274/49 personal baseline.
        for name, count, place in [('Boo Cinema', 4, 1), ('DK Pass', 5, 2),
                                   ('Crown City', 20, 3), ('Rainbow Road', 20, 10)]:
            order = players[1:]
            order.insert(place - 1, players[0])
            for i in range(count):
                key = f'{name}-{i}'
                teams.create_race(key, name)
                teams.submit_result(key, order)
        source = 'Unknown course: DK Pass'
        teams.create_race('pending', source)
        teams.create_race('spaces', 'Unknown course: DK  Pass')
        app.switch_tracker_mode('ffa', session)
        ffa = app.store
        ffa.create_race('ffa', source)
        ffa.review_result('ffa', [{'name': f'P{i}'} for i in range(12)])
        app.switch_tracker_mode('mogi', ffa.active_session()['id'])
        server = make_server(app, 0)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        errors = []
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                page = browser.new_page(viewport={'width': 1440, 'height': 980})
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(f'http://127.0.0.1:{server.server_address[1]}')
                page.locator('#auto-refresh').uncheck()
                page.locator('#tab-statistics').click()
                page.locator('#mogi-stats-scope').select_option('teams')
                table = page.locator('#stats-courses')
                names = table.locator('tbody button')
                expect(names).to_have_count(4)
                best = table.get_by_role('button', name='Best overall', exact=True)
                best.click()
                expect(names).to_have_text(['Crown City', 'DK Pass', 'Rainbow Road', 'Boo Cinema'])
                expect(table.locator('tbody td:last-child')).to_have_text(['3.86', '4.39', '8.53', '—'])
                best.click()
                expect(names).to_have_text(['Rainbow Road', 'DK Pass', 'Crown City', 'Boo Cinema'])
                table.get_by_role('button', name='Your average').click()
                expect(names.first).to_have_text('Boo Cinema')
                dialog = page.locator('#course-rename')
                old = dialog.locator('#rename-source')
                new = dialog.locator('#rename-target')
                apply = dialog.locator('#rename-apply')
                page.locator('#tab-statistics').click()
                page.locator('#stats-rename').click()
                old.select_option(value=source)
                expect(apply).to_be_disabled()
                new.fill(source)
                expect(apply).to_be_disabled()
                new.fill('DK Pass')
                expect(dialog).to_contain_text('1 Teams')
                expect(dialog).to_contain_text('1 FFA')
                expect(dialog).to_contain_text('1 pending')
                page.keyboard.press('Escape')
                expect(dialog).to_be_hidden()
                assert teams.get_race('pending')['course'] == source
                page.locator('#tab-settings').click()
                page.locator('#migration-section > summary').click()
                page.locator('#migration-rename').click()
                old.select_option(value=source)
                new.fill('DK Pass')
                page.set_viewport_size({'width': 360, 'height': 800})
                assert dialog.evaluate('(d) => d.scrollWidth <= d.clientWidth')
                with app.lock:
                    teams.create_race('late', source)
                apply.click()
                expect(dialog.locator('#rename-status')).to_contain_text('changed')
                assert ffa.get_race('ffa')['course'] == source
                dialog.locator('#rename-cancel').click()
                page.locator('#tab-statistics').click()
                page.locator('#stats-rename').click()
                old.select_option(value=source)
                new.fill('DK Pass')
                expect(dialog).to_contain_text('2 Teams')
                apply.click()
                expect(dialog).to_be_hidden()
                assert teams.get_race('spaces')['course'] == 'Unknown course: DK  Pass'
                assert teams.get_race('pending')['course'] == ffa.get_race('ffa')['course'] == 'DK Pass'
                page.locator('#mogi-stats-scope').select_option('all')
                expect(page.locator('#stats-courses tr').filter(has_text='DK Pass').locator('td').nth(1)).to_have_text('6')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
            app.close()
    print('Exact Mogi course rename and Best overall ordering passed.')


if __name__ == '__main__':
    main()
