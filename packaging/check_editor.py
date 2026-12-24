"""Exercise the unpacked candidate using synthetic examples and installed Chrome."""
from contextlib import contextmanager
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from threading import Event, Thread

from playwright.sync_api import expect, sync_playwright


@contextmanager
def editor(binary, browser, normal=False):
    args = [str(binary)] if normal else [str(binary), '--no-browser']
    with subprocess.Popen(args, cwd=binary.parent,
                          stdout=subprocess.PIPE, text=True) as process:
        page = browser.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(error.name))
        try:
            line = process.stdout.readline().strip()
            if not re.fullmatch(r'Open http://127\.0\.0\.1:[0-9]+/#[a-f0-9]{48}', line):
                raise RuntimeError('No local editor URL')
            if normal:
                # The automation tab is still blank. Only the OS browser has the URL.
                connected = Event()

                def wait_for_review():
                    for message in process.stdout:
                        if message.strip() == 'Editor connected.':
                            connected.set()
                            return

                Thread(target=wait_for_review, daemon=True).start()
                if not connected.wait(40):
                    raise RuntimeError('No authenticated review from the default browser')
                print('Default browser completed initial review')
            page.set_default_timeout(15000)
            try:
                page.goto(line[5:])
            except Exception:
                raise RuntimeError('Editor did not open') from None
            expect(page.locator('#sql')).to_be_visible()
            yield page
            assert not errors, errors
        finally:
            page.close()
            process.terminate()
            process.wait(timeout=10)


def check(binary):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True)
        with editor(binary, browser) as page:
            page.locator('#importMeta').click()
            page.locator('#sample').click()
            expect(page.locator('#info')).to_contain_text('5 columns')
            page.locator('#tryDemo').click()
            findings = page.locator('#items button')
            expect(findings).to_have_count(1)
            expect(findings).to_contain_text('OL002')
            findings.click()
            assert page.locator('#sql').evaluate(
                'q => q.value.slice(q.selectionStart,q.selectionEnd)') == 'NOT'
            print('Sample schema, review and navigation passed')
            page.locator('#planOpen').click()
            page.locator('#planDemo').click()
            cards = page.locator('#planReport .planCard')
            expect(cards).to_have_count(2)
            cards.last.click()
            expect(cards.last).to_have_attribute('aria-pressed', 'true')
            page.locator('#planClose').click()
            print('Sample plan comparison passed')
            sql = 'declare v_total number; begin v_total := 3; end;'
            field = page.locator('#sql')
            field.fill(sql)
            start = sql.rindex('v_total')
            field.evaluate('(q,i) => q.setSelectionRange(i,i+7)', start)
            page.locator('#definitionBtn').click()
            page.wait_for_function(
                'i => document.querySelector("#sql").selectionStart === i',
                arg=sql.index('v_total'), timeout=10000)
            selection = 'q => [q.selectionStart, q.selectionEnd]'
            assert field.evaluate(selection) == [8, 15]
            page.locator('#backBtn').click()
            assert field.evaluate(selection) == [start, start + 7]
            expect(field).to_have_value(sql)
            print('Declaration and return navigation passed')
            source = 'create or replace procedure app.q is\nbegin\n  null;\nend;'
            field.fill(source)
            page.locator('#errorsOpen').click()
            log = 'ORA-06502: character to number conversion error\nORA-06512: at "APP.P", line 3'
            requests = []
            page.on('request', lambda request: requests.append(request.post_data or ''))
            page.locator('#oracleLog').fill(log)
            page.locator('#oracleDiagnose').click()
            frame = page.locator('#oracleDiagnosis article').last
            expect(frame).to_contain_text('Object not verified')
            expect(frame.get_by_role('button', name='Reported line', exact=False)).to_have_count(0)
            page.locator('#errorsClose').click()
            field.fill(source.replace('app.q', 'app.p'))
            page.locator('#errorsOpen').click()
            page.locator('#oracleDiagnose').click()
            frame.get_by_role('button', name='Reported line', exact=False).click()
            assert field.evaluate('q => q.selectionStart') == source.index('  null')
            assert all('character to number conversion error' not in data for data in requests)
            print('Offline error stack diagnosis and object navigation passed')
            statement = "begin execute immediate 'delete from t where id=:x or id=:x' using 1; end;"
            field.fill(statement)
            page.locator('#errorsOpen').click()
            page.locator('#oracleLog').fill('ORA-01008: not all variables bound')
            page.locator('#oracleDiagnose').click()
            candidate = page.locator('#oracleDiagnosis button').filter(has_text='bind placeholders / USING')
            expect(candidate).to_have_count(1)
            expect(candidate).to_contain_text('2 ≠ 1')
            expect(candidate).to_contain_text('Code match')
            candidate.click()
            assert field.evaluate('q => q.value.slice(q.selectionStart,q.selectionEnd)').lower() == 'execute'
            print('Shared source evidence and dynamic bind navigation passed')
        with editor(binary, browser, normal=True) as page:
            expect(page.locator('#schema')).to_contain_text('No schema loaded')
            print('Fresh launch passed')
        browser.close()


if __name__ == '__main__':
    target = sys.argv[1]
    version = Path('VERSION').read_text(encoding='ascii').strip()
    archive = Path(f'OraLens-{version}-{target}.zip').resolve()
    with tempfile.TemporaryDirectory() as tmp:
        if sys.platform == 'darwin':
            subprocess.check_call(['ditto', '-x', '-k', archive, tmp])
            name = 'OraLens'
        else:
            shutil.unpack_archive(archive, tmp)
            name = 'OraLens.exe'
        check(Path(tmp) / 'OraLens' / name)
