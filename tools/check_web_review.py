"""Run with Playwright and Chromium against the standalone browser reviewer."""
import json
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
    for code in [f"OL{i:03}" for i in (1,3,4,5,9,11,12,13,15,16,17,18,20,21,22,23,24,25,26,27,28,31,32,33,35)]:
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
    example = "select 'from where' from dual /* keep */ where id=null"
    sql.fill(example)
    assert page.locator("#paint .kw").count() == 4
    page.click("#format")
    assert "\n" in sql.input_value() and "'from where'" in sql.input_value() and "/* keep */" in sql.input_value()
    with page.expect_download() as downloaded:
        page.click("#export")
    report = json.loads(downloaded.value.path().read_text())
    assert report["checks"] == 25 and report["findings"][0]["code"] == "OL005"
    assert "/* keep */" not in json.dumps(report) and "from where" not in json.dumps(report)
    page.click("#undo")
    assert sql.input_value() == example
    page.click("#lang")
    assert "Сравнение" in notes.first.inner_text() and sql.input_value() == example
    page.click("#summary")
    page.fill("#search", "OL005")
    assert page.locator("#rules li").count() == 1
    assert page.locator("#rules a").get_attribute("href") == "https://ravillukmanov.github.io/OraLens/review.html#OL005"
    assert page.locator("#rules pre").count() == 2
    page.click("#clear")
    assert page.is_disabled("#export")
    page.locator("#rules button").last.click()
    assert "IS NULL" in sql.input_value() and notes.count() == 0
    page.click("#lang")
    page.click("#summary")
    for width in [390, 1280]:
        page.set_viewport_size(dict(width=width,height=820))
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
    assert not requests and not errors, (requests,errors)
    page.goto((root / "docs/practice.html").as_uri())
    seen = set()
    for i in range(5):
        seen.add(page.inner_text("#query"))
        page.locator("#answers button").first.click()
        assert page.locator("#answers button:disabled").count() == 3
        assert page.locator("#answers .correct").count() == 1
        assert page.inner_text("#feedback")
        assert (root / "docs" / page.get_attribute("#guide", "href")).is_file()
        page.click("#next")
    assert len(seen) == 5 and "Question 1" in page.inner_text("#count")
    assert not errors, errors
    print("All 25 demos, controls, navigation, limits, layout and network checks passed.")
    browser.close()
