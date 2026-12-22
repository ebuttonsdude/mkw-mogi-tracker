"""Chromium: queue recommendations use independent, equally weighted players."""
from itertools import count
from pathlib import Path
import tempfile
import threading

from mkw_tracker.server import Application, make_server


def main():
    from playwright.sync_api import expect, sync_playwright

    with tempfile.TemporaryDirectory() as root:
        app = Application(Path(root) / 'tracker.sqlite3', root)
        store = app.store
        session = store.active_session()['id']
        party = [store.add_player(name)['id'] for name in ('Me', 'Ada', 'Bo', 'Tess', 'Kai')]
        others = [store.add_player(f'P{i}')['id'] for i in range(11)]
        store.set_you_player(party[0], session)
        for friend in party[1:]:
            store.set_friend(friend, True, session)

        keys = count()

        def races(name, n, places):
            for _ in range(n):
                rest = iter(others)
                order = [party[places.index(place)] if place in places else next(rest)
                         for place in range(1, 13)]
                key = str(next(keys))
                store.create_race(key, name)
                store.submit_result(key, order)

        races('Crown City', 5, [1, 2, 12])
        races('Crown City', 10, [1])  # My extra starts should not drown out Bo's.
        races('DK Pass', 5, [3, 2])
        races('DK Pass', 5, [None, None, 1])  # Bo never played DK Pass with us.
        races('Boo Cinema', 5, [4, 5, 6])
        races('Unknown course: OCR', 5, [1, 2, 3])
        races('Rainbow Road', 1, [1, 2, 3, 4])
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
                panel = page.locator('#group-picks')
                picks = panel.locator('li button')
                ada = panel.get_by_label('Ada', exact=True)
                bo = panel.get_by_label('Bo', exact=True)
                expect(picks).to_have_count(0)
                ada.check()
                expect(picks).to_have_text(['Crown City', 'DK Pass', 'Boo Cinema'])
                expect(panel.locator('li strong').first).to_have_text('1.90')
                bo.check()
                expect(picks).to_have_text(['DK Pass', 'Crown City', 'Boo Cinema'])
                # Personal baselines are 56/31, 57/21 and 113/21 respectively.
                expect(panel.locator('li strong').first).to_have_text('2.87')
                expect(panel.locator('li').first).to_contain_text('Bo: 1.00 (5 starts)')
                picks.first.click()
                expect(page.locator('#trend-course')).to_have_value('DK Pass')
                page.locator('#compare-courses').check()
                page.evaluate('refresh(false, true)')
                expect(bo).to_be_checked()
                expect(picks.first).to_have_text('DK Pass')
                page.set_viewport_size({'width': 360, 'height': 800})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                panel.get_by_label('Tess', exact=True).check()
                expect(panel).to_contain_text('Tentative')
                expect(picks).to_have_text(['Rainbow Road'])
                panel.get_by_label('Kai', exact=True).check()
                expect(panel).to_contain_text('No named course')
                expect(picks).to_have_count(0)
                page.locator('#mogi-stats-scope').select_option('session')
                expect(panel.locator(':checked')).to_have_count(0)
                ada.check()
                expect(picks.first).to_have_text('Crown City')
                with app.lock:
                    store.set_you_player(None, session)
                page.evaluate('refresh(false, true)')
                expect(panel).to_be_hidden()
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
            app.close()
    print('Mogi group picks, sample sizes, independent starts and narrow layout passed.')


if __name__ == '__main__':
    main()
