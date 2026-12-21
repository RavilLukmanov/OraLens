"""Run with Playwright and Chromium against the standalone browser reviewer."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.environ.get("BROWSER_CHANNEL","chrome"))
    page = browser.new_page()
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto((root / "docs/review.html").as_uri())
    page.on("request", lambda r: requests.append(r.url))
    page.set_default_timeout(3000)
    sql = page.locator("#sql")
    notes = page.locator("#results button")
    for code in ["OL001","OL005","OL011","OL015","OL018","OL024","OL026"]:
        page.click("#clear")
        page.select_option("#sample", code)
        page.click("#load")
        assert notes.count() == 1 and code in notes.first.inner_text(), code
        notes.first.click()
        assert sql.evaluate("q=>q.selectionEnd>q.selectionStart")
    for text in [
        "select q'[where x=null]' from dual /* delete from books */",
        """select "NULL", 'it''s = NULL' from dual -- /0""",
        "select 9/0.75 from dual where a between 3 and 7 or b=2",
        "select * from t where (a=1 or b=2) and c is not null",
        "update t set x=(select 1 from dual) where y is null",
        "select * from t where k not in (select x from t where y is null)",
    ]:
        sql.fill(text)
        page.click("#run")
        assert page.inner_text("#state").startswith("No matches"), text
    sql.fill("update t set a=(select x from s where k=1);\nselect '😀' from dual where b=null;")
    sql.press("Control+Enter")
    assert notes.count()==2 and "OL026" in notes.first.inner_text()
    notes.last.click()
    assert sql.evaluate("q=>q.value.slice(q.selectionStart,q.selectionEnd)")=="="
    sql.fill("select 'oops")
    assert notes.count()==0
    page.click("#run")
    assert 'Unclosed' in page.inner_text("#state")
    sql.fill('x'*50001)
    page.click("#run")
    assert 'Limit exceeded' in page.inner_text("#state")
    page.click('#clear')
    assert not sql.input_value()
    for width in [390, 1280]:
        page.set_viewport_size(dict(width=width,height=820))
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
    assert not requests and not errors, (requests,errors)
    print("All seven demos, controls, navigation, limits, layout and network checks passed.")
    browser.close()
