"""Chromium acceptance for Mogi course sorting, selection and recent form."""
from pathlib import Path
import tempfile
import threading

from mkw_tracker.server import Application, make_server


def main():
    from playwright.sync_api import expect, sync_playwright

    with tempfile.TemporaryDirectory() as root:
        app = Application(Path(root) / 'scores.sqlite', root)
        store = app.store
        session = store.active_session()['id']
        ids = [store.add_player(f'Racer {i}')['id'] for i in range(13)]
        store.set_you_player(ids[0], session)
        store.set_friend(ids[1], True, session)

        def finish(key, course, position):
            players = ids[1:12]
            players.insert((position or 1) - 1, ids[0] if position else ids[12])
            store.create_race(key, course)
            store.submit_result(key, players)

        salty = 'Salty Salty Speedway'
        for i, place in enumerate([10, 9, 8, 7, 6, 8, 7, 6, 5, 4, 5, 4, 3, 2, 1]):
            finish(str(i), salty if i else 'Salty  Salty Speedway', place)
        finish('b', 'Boo Cinema', 1)
        finish('c', 'Crown City', None)
        finish('d', 'Crown City', None)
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
                titles = page.locator('#stats-courses tbody button')
                chart = page.locator('#course-trend')
                picker = page.locator('#trend-course')
                expect(titles).to_have_text([salty, 'Crown City', 'Boo Cinema'])
                expect(page.locator('#stats-players th')).to_have_text(['Player', 'Races', 'Average finish', 'Podiums'])
                expect(picker).to_have_value(salty)
                expect(chart.locator('svg circle')).to_have_count(15)
                expect(chart).to_contain_text('3.00')
                expect(chart).to_contain_text('5.00 places better')
                expect(chart).to_contain_text('3.00 places better')
                means = chart.locator('svg .trend-mean')
                full_series = means.get_attribute('points').split()
                page.locator('#trend-range').select_option('10')
                zoom = means.get_attribute('points').split()
                assert len(zoom) == 10
                assert [p.split(',')[1] for p in zoom] == [p.split(',')[1] for p in full_series[-10:]]
                expect(chart.locator('svg circle')).to_have_count(10)

                def sort(label):
                    page.locator('#stats-courses thead').get_by_role('button', name=label, exact=True).click()

                sort('Your average')
                expect(titles).to_have_text(['Boo Cinema', salty, 'Crown City'])
                sort('Your average')
                expect(titles).to_have_text([salty, 'Boo Cinema', 'Crown City'])
                expect(page.locator('#stats-courses [aria-sort=descending]')).to_contain_text('Your average')
                titles.last.click()
                expect(chart).to_contain_text('No confirmed starts')
                expect(chart.locator('svg')).to_have_count(0)
                sort('Course')
                expect(titles).to_have_text(['Boo Cinema', 'Crown City', salty])
                titles.first.click()
                expect(picker).to_have_value('Boo Cinema')
                expect(page.locator('#trend-range')).to_have_value('all')
                expect(page.locator('#trend-range')).to_be_disabled()
                expect(chart.locator('svg circle')).to_have_count(1)
                expect(chart).not_to_contain_text('places better')
                sort('Your starts')
                expect(titles).to_have_text([salty, 'Boo Cinema', 'Crown City'])
                sort('Room races')
                expect(titles).to_have_text([salty, 'Crown City', 'Boo Cinema'])
                page.locator('#compare-courses').check()
                sort('Racer 1')
                expect(titles).to_have_text([salty, 'Boo Cinema', 'Crown City'])
                sort('Racer 1 starts')
                expect(titles).to_have_text([salty, 'Crown City', 'Boo Cinema'])
                picker.select_option(salty)
                page.evaluate('refresh(false, true)')
                expect(picker).to_have_value(salty)
                expect(chart.locator('svg circle')).to_have_count(10)
                expect(page.locator('#stats-courses [aria-sort=descending]')).to_contain_text('Racer 1')
                page.set_viewport_size({'width': 360, 'height': 800})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.locator('#mogi-stats-scope').select_option('ffa')
                expect(page.locator('#stats-tables')).to_be_hidden()
                page.locator('#mogi-stats-scope').select_option('session')
                expect(chart).to_be_visible()
                with app.lock:
                    store.set_you_player(None, session)
                page.evaluate('refresh(false, true)')
                expect(chart).to_be_hidden()
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
            app.close()
    print('Course sorting, recent form, chart scope, selection and narrow layout passed.')


if __name__ == '__main__':
    main()
