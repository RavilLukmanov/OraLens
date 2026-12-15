"""Capture the synthetic Desktop tour using a local Chrome installation."""
from threading import Thread
from playwright.sync_api import sync_playwright
from desktop import Handler, HTTPServer, ROOT, TOKEN


def capture():
    with HTTPServer(('127.0.0.1', 0), Handler) as server, sync_playwright() as pw:
        server.address = '127.0.0.1:' + str(server.server_port)
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(channel='chrome')
        page = browser.new_page(viewport={'width': 1440, 'height': 920})

        def save(name):
            page.screenshot(path=ROOT / 'assets' / (name + '.jpg'), type='jpeg', quality=88)

        page.goto('http://' + server.address + '/' + TOKEN)
        page.wait_for_selector('#items .issue')
        save('review')
        page.click('#format')
        page.wait_for_selector('#fmtNew:enabled')
        save('format')
        page.click('#fmtClose')
        page.click('#importMeta')
        page.click('#sample')
        page.wait_for_selector('#tryDemo')
        save('schema')
        page.click('#dismiss')
        page.fill('#sql', (ROOT / 'core/lineage.sql').read_text())
        page.click('#run')
        page.get_by_text('Column sources', exact=False).click()
        page.locator('details button').filter(has_text='V.CAPTION').wait_for()
        save('lineage')
        browser.close()
        server.shutdown()


if __name__ == '__main__':
    capture()
