"""Capture the synthetic Desktop tour using a local Chrome installation."""
import json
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

        page.goto('http://' + server.address + '/#' + TOKEN)
        page.wait_for_selector('#items .issue')
        assert page.url == 'http://' + server.address + '/'
        page.reload()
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
        page.click('#depTab')
        page.click('#depExample')
        page.wait_for_selector('#depRows button:nth-child(8)')
        save('dependencies')
        page.locator('#depGraph button').filter(has_text='ATTRIBUTED').first.click()
        assert page.locator('#depRows button').count() == 3
        page.get_by_text('Show all references', exact=True).click()
        page.select_option('#depOp', 'CALL')
        assert page.locator('#depRows button').count() == 2
        page.fill('#depSearch', 'audit_log')
        page.locator('#depRows button').click()
        assert page.locator('#sql').evaluate("e => e.value.slice(0,e.selectionStart).split('\\n').length") == 17
        page.fill('#sql', 'select * from demo.fresh')
        assert page.locator('#depPanel').is_hidden()
        page.click('#depTab')
        page.locator('#depRows button').filter(has_text='DEMO.FRESH').wait_for()
        page.click('#planOpen')
        page.click('#planDemo')
        page.wait_for_selector('#planReport .gap')
        assert '00:00:00.12' in page.locator('.planCard').first.inner_text()
        assert '180 (1)' in page.locator('.planGrid').first.inner_text()
        save('plans')
        page.click('#planReport [data-step="1"]')
        assert page.locator('#planReport .planGrid').first.locator('tbody tr').count() == 2
        page.locator('.planCard').last.click()
        page.locator('#planReport .join').filter(has_text='HASH JOIN').wait_for()
        page.click('#planInput summary')
        page.click('#planClear')
        page.fill('#planA', 'not a plan')
        page.click('#planAnalyze')
        page.locator('#planMessage').filter(has_text='DBMS_XPLAN').wait_for()
        page.fill('#planA', '| Id | Operation | Rows |\n| 0 | SELECT STATEMENT | 12 |')
        page.click('#planAnalyze')
        page.wait_for_selector('.planCard')
        assert page.locator('.planCard').count() == 1
        page.click('#planClose')
        assert page.input_value('#sql') == 'select * from demo.fresh'
        page.set_input_files('#file', dict(name='invalid.sql', mimeType='text/plain', buffer=b'\xff'))
        page.wait_for_selector('#fileProblem')
        page.click('#fileProblem button')
        assert page.input_value('#sql') == 'select * from demo.fresh'
        sample = ('\ufeff-- Тест\r\n' + 'select 1 from dual where x = null;\r\n' * 205).encode()
        page.set_input_files('#file', dict(name='batch.sql', mimeType='text/plain', buffer=sample))
        page.get_by_text('batch.sql', exact=True).wait_for()
        with page.expect_download() as save_copy:
            page.click('#save')
        assert save_copy.value.path().read_bytes() == sample
        page.click('#run')
        page.wait_for_selector('#findingForward')
        assert page.locator('#items .issue').count() == 100
        page.click('#findingForward')
        page.click('#findingForward')
        assert page.locator('#items .issue').count() == 5
        page.locator('#items .issue').last.click()
        assert 'Ln 206' in page.inner_text('#pos')
        with page.expect_download() as export:
            page.click('#export')
        assert len(json.loads(export.value.path().read_text())['findings']) == 205
        page.click('#findingBack')
        assert page.locator('#items .issue').count() == 100
        browser.close()
        server.shutdown()


if __name__ == '__main__':
    capture()
