"""Chromium: sortable Head-to-head summaries and per-friend course tables."""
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
        you, alex, bo, cal = [store.add_player(f'Racer {i}')['id'] for i in range(4)]
        fillers = [store.add_player(f'Other {i}')['id'] for i in range(10)]
        store.set_you_player(you, session)
        for friend in (alex, bo, cal):
            store.set_friend(friend, True, session)

        def finish(key, course, *named):
            players = fillers.copy()
            for player, place in sorted(named, key=lambda pair: pair[1]):
                players.insert(place - 1, player)
            store.create_race(key, course)
            store.submit_result(key, players)

        # Alex shares three races (two wins), Bo two (one win), Cal never shares.
        finish('a', 'Rainbow Road', (you, 1), (alex, 2))
        finish('b', 'Rainbow Road', (you, 1), (alex, 2))
        finish('g', 'Trail', (alex, 1), (you, 3))
        finish('c', 'Crown City', (you, 1), (bo, 3))
        finish('d', 'Crown City', (bo, 2), (you, 3))
        finish('e', 'Trail', (alex, 1), (cal, 2))  # You sit out; Cal shares nothing.
        server = make_server(app, 0)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        errors = []
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                page = browser.new_page(viewport={'width': 1280, 'height': 960})
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(f'http://127.0.0.1:{server.server_address[1]}')
                page.locator('#auto-refresh').uncheck()
                page.locator('#tab-statistics').click()
                # The loaded-session scope keeps bare player ids on the disclosures.
                page.locator('#mogi-stats-scope').select_option('session')
                matchups = page.locator('#friend-matchups')
                summaries = matchups.locator('details summary')
                expect(page.locator('#matchup-controls')).to_be_visible()
                # Default order is the backend name order; the unshared friend is a null line.
                expect(summaries.nth(0)).to_contain_text('Racer 1')
                expect(summaries.nth(1)).to_contain_text('Racer 2')
                expect(matchups.locator('p')).to_contain_text('Racer 3')
                # Changing to a count or rate reads high-first; reverse flips to low-first.
                page.locator('#matchup-sort').select_option('race_count')
                expect(summaries.nth(0)).to_contain_text('Racer 1')  # 3 shared starts first.
                expect(summaries.nth(1)).to_contain_text('Racer 2')
                page.locator('#matchup-reverse').click()
                expect(page.locator('#matchup-reverse')).to_have_text('Ascending')
                expect(summaries.nth(0)).to_contain_text('Racer 2')
                expect(summaries.nth(1)).to_contain_text('Racer 1')
                expect(matchups.locator(':scope > :last-child')).to_contain_text('Racer 3')
                # Win rate also reads high-first and keeps nulls last in either direction.
                page.locator('#matchup-sort').select_option('rate')
                expect(summaries.nth(0)).to_contain_text('Racer 1')  # 2/3 ahead of 1/2
                expect(summaries.nth(1)).to_contain_text('Racer 2')
                # Averages read low-first (better); Alex's 5/3 stays ahead of Bo's 2.0.
                page.locator('#matchup-sort').select_option('your_average_finish')
                expect(page.locator('#matchup-reverse')).to_have_text('Ascending')
                expect(summaries.nth(0)).to_contain_text('Racer 1')
                expect(summaries.nth(1)).to_contain_text('Racer 2')
                page.locator('#matchup-sort').select_option('friend_average_finish')
                page.locator('#matchup-reverse').click()
                expect(summaries.first).to_contain_text('Racer 2')
                expect(matchups.locator(':scope > :last-child')).to_contain_text('Racer 3')
                page.locator('#matchup-reverse').click()
                alex_panel = page.locator(f'#friend-matchups details[data-player="{alex}"]')
                rows = alex_panel.locator('tbody tr')
                # Default course order: most races first.
                expect(rows.nth(0).locator('td').nth(0)).to_have_text('Rainbow Road')
                expect(rows.nth(0).locator('td').nth(1)).to_have_text('2')
                expect(rows.nth(1).locator('td').nth(0)).to_have_text('Trail')
                # The W–L cell carries the per-row win rate tooltip.
                expect(rows.nth(0).locator('td').nth(2)).to_have_attribute('title', '100% win rate')
                # Races toggles direction on repeat clicks.
                alex_panel.locator('thead button', has_text='Races').click()
                expect(rows.nth(0).locator('td').nth(0)).to_have_text('Trail')
                alex_panel.locator('thead button', has_text='Races').click()
                expect(rows.nth(0).locator('td').nth(0)).to_have_text('Rainbow Road')
                alex_panel.locator('thead button', has_text='W–L').click()
                expect(rows.first.locator('td').first).to_have_text('Rainbow Road')
                expect(alex_panel.locator('th[aria-sort=descending]')).to_have_text('W–L')
                # Both average headers sort independently: Your avg. descending then Their avg.
                alex_panel.locator('thead button', has_text='Your avg.').click()
                expect(rows.nth(0).locator('td').nth(0)).to_have_text('Rainbow Road')  # 1.00 first
                alex_panel.locator('thead button', has_text='Your avg.').click()
                expect(rows.nth(0).locator('td').nth(0)).to_have_text('Trail')  # 3.00 first
                alex_panel.locator('thead button', has_text='Their avg.').click()
                expect(rows.nth(0).locator('td').nth(0)).to_have_text('Trail')  # 1.00 before 2.00
                # A refreshed result re-renders but keeps the chosen sort and updates the row.
                with app.lock:
                    finish('h', 'Rainbow Road', (alex, 1), (you, 2))
                page.evaluate('refresh(false, true)')
                expect(rows.nth(0).locator('td').nth(0)).to_have_text('Trail')
                expect(rows.nth(1).locator('td').nth(0)).to_have_text('Rainbow Road')
                expect(rows.nth(1).locator('td').nth(1)).to_have_text('3')
                expect(page.locator('#matchup-reverse')).to_have_text('Ascending')
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
            app.close()
    print('Head-to-head summary and course-table sorting passed.')


if __name__ == '__main__':
    main()
