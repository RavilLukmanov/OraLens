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
    page.click("#load")
    assert "OL005" in notes.first.inner_text()
    page.click("#lang")
    assert page.inner_text("#load") == "Показать после"
    page.click("#load")
    assert "IS NULL" in sql.input_value() and not notes.count()
    page.click("#lang")
    sql.fill("select 42 from dual")
    page.once("dialog", lambda dialog: dialog.dismiss())
    page.click("#load")
    assert sql.input_value() == "select 42 from dual"
    page.click("#quizTitle")
    for answer, fragment in [(1, "IS NULL"), (0, "NOT IN (2,5)"), (1, "AND b.active=1")]:
        page.click(f"#option{1-answer}")
        assert "Try again" in page.inner_text("#feedback")
        assert not page.is_visible("#solution")
        page.click(f"#option{answer}")
        assert fragment in page.inner_text("#solution")
        page.click("#lang")
        assert "Верно" in page.inner_text("#feedback")
        page.click("#lang")
        page.click("#nextQuiz")
    assert "1 / 3" in page.inner_text("#question")
    assert sql.input_value() == "select 42 from dual"
    page.click("#quizTitle")
    for code in [f"OL{i:03}" for i in (1,3,4,5,9,11,12,13,15,16,17,18,20,21,22,23,24,25,26,27,28,31,32,33,35)]:
        page.click("#clear")
        page.select_option("#sample", code)
        page.click("#load")
        assert notes.count() == 1 and code in notes.first.inner_text(), code
        before = sql.input_value()
        page.click("#load")
        assert sql.input_value() != before, code
        page.click("#load")
        assert sql.input_value() == before, code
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
    sql.fill("begin select upper(x) into v from t where upper(x)='A'; end;")
    page.click("#run")
    assert notes.count()==0 and "Additional browser hints" in page.inner_text("#profile")
    page.locator("#profile details").last.locator("summary").click()
    page.locator("#profile button").last.click()
    assert sql.evaluate("q=>q.selectionStart===q.value.lastIndexOf('upper')")
    sql.fill("select 'oops")
    assert notes.count()==0
    page.click("#run")
    assert 'Unclosed' in page.inner_text("#state")
    sql.fill("select 1 from dual where id=null".rjust(500000))
    page.click("#run")
    assert notes.count() == 1 and "Warning" in notes.first.inner_text()
    sql.fill('x'*500001)
    page.click("#run")
    assert 'Limit exceeded' in page.inner_text("#state")
    page.click('#clear')
    assert not sql.input_value()
    def sample(name, data):
        return dict(name=name, mimeType="text/plain", buffer=data)
    page.set_input_files("#files", [
        sample("a.sql", b"select id from t where id=null"),
        sample("b.PLS", b"begin commit; end;"),
        sample("c.sql", b"select )"),
        sample("d.sql", b"x"*500001),
        sample("e.sql", "select title from books where title like '%книга'".encode("cp1251")),
    ])
    page.wait_for_selector("#fileList button")
    assert "3 / 5" in page.inner_text("#batchState")
    assert page.locator("#batchStats progress").evaluate_all("bars=>bars.map(b=>b.value)") == [1,1]
    assert page.locator("#fileList button").nth(3).is_disabled()
    assert not sql.input_value()
    page.locator("#fileList button").last.click()
    assert "книга" in sql.input_value() and "OL011" in notes.first.inner_text()
    page.click("#dropBatch")
    assert page.locator("#fileList button").count() == 0
    page.click("#clear")
    import zipfile
    import xml.etree.ElementTree as ET
    page.set_input_files("#files", [
        sample("private.txt", b"Notes 1)\nselect secret from t where id=null;\nEnd)"),
        sample("b.pkb", b"select id from t where title like '%a';"),
        sample("c.pks", b"begin null; end;"),
        sample("d.plsql", b"begin null; end;"),
    ])
    page.wait_for_selector("#fileList button")
    assert "4 / 4" in page.inner_text("#batchState")
    page.click("#forward")
    assert "secret" in sql.input_value()
    page.click("#forward")
    assert "like" in sql.input_value()
    page.select_option("#filter", "warning")
    assert notes.count() == 0
    page.click("#back")
    assert notes.count() == 1
    with page.expect_download() as book:
        page.click("#excel")
    with zipfile.ZipFile(book.value.path()) as z:
        sheet = z.read("xl/worksheets/sheet1.xml")
        for path in z.namelist():
            ET.fromstring(z.read(path))
        assert b"Warnings" in z.read("xl/worksheets/sheet2.xml")
        assert b"OL011" in z.read("xl/worksheets/sheet3.xml")
        assert b"private.txt" not in b"".join(z.read(path) for path in z.namelist())
        assert b"secret" not in sheet and b"private.txt" not in sheet
        assert b"OL005" in sheet and b"OL011" in sheet
    page.select_option("#filter", "")
    page.click("#dropBatch")
    page.click("#clear")
    sql.fill("select * from (select 'JOIN UNION' from dual /* SELECT */) union select * from dual")
    page.click("#run")
    assert "SELECT · 3 / JOIN · 0 / Nested levels · 1 / Set operators · 1" in page.inner_text("#profile")
    assert "Performance checks · 2" in page.inner_text("#profile")
    sql.fill("select a.id from t a left join t b on a.id=b.id where nvl(a.x,0)=1")
    page.click("#run")
    tips = page.text_content("#profile")
    assert tips.index("P1 · LEFT_JOIN") < tips.index("P2 · FILTER_FN") < tips.index("P3 · SOURCE")
    for literal in ["a", "A"]:
        sql.fill(f"select (select id from t where x='a'),(SELECT id FROM t WHERE x='{literal}') from dual")
        page.click("#run")
        assert ("SUBQUERY" in page.text_content("#profile")) == (literal == "a")
    sql.fill("with scoped as (select id from books) select a.id from scoped a where exists (select 1 from loans b where b.id=a.id)")
    page.click("#run")
    assert "CORRELATED" in page.text_content("#profile")
    assert "CTE_UNUSED" not in page.text_content("#profile")
    page.click("#map summary")
    page.fill("#map input", "books")
    assert page.locator("#map button").count() == 2
    page.locator("#map button").last.click()
    assert sql.evaluate("q=>q.value.slice(q.selectionStart,q.selectionEnd)") == "books"
    page.click("#map summary")
    for query, key in [
        ("select a.id from t a join b x on x.id=a.id join c y on y.id=a.id", "FANOUT"),
        ("select distinct id from t group by id", "DISTINCT_GROUP"),
        ("select 1,id from t union select 2,id from u", "UNION_TAG"),
        ("with z as (select id from t) select id from u", "CTE_UNUSED"),
    ]:
        sql.fill(query)
        page.click("#run")
        assert key in page.text_content("#profile")
    sql.fill("create or replace package body demo as procedure helper is begin null; end helper; procedure run(p_unused number) is spare number; unused_var number; begin helper; open cur; commit; commit; execute immediate 'select :x+:x from dual' into spare using 1; exception when others then null; end run; end demo;")
    page.click("#run")
    page.click("#pl summary")
    assert "RUN → HELPER" in page.inner_text("#pl")
    for key in ["PARAM", "LOCAL", "DOUBLE_COMMIT", "BINDS", "CURSOR_CLOSE", "HANDLER"]:
        assert key in page.text_content("#profile")
    page.get_by_text("RUN → HELPER", exact=True).click()
    assert sql.evaluate("q=>q.value.slice(q.selectionStart,q.selectionEnd)") == "helper"
    for statement in [
        "begin execute immediate 'begin f(:p,:p); end;' using 1; end;",
        "begin execute immediate 'select :p+:p from dual' into n using 1,2; end;",
    ]:
        sql.fill(statement)
        page.click("#run")
        assert "BINDS" not in page.text_content("#profile")
    nested = "procedure p is x number; procedure f is begin x:=1; end; begin f; end;"
    sql.fill(nested)
    page.click("#run")
    assert "P.F" in page.text_content("#pl") and "LOCAL" not in page.text_content("#profile")
    for statement, key in [
        (nested.replace("f is", "f is x number;"), "LOCAL"),
        ("begin return; x:=2; end;", "UNREACHABLE"),
        ("begin loop null; end loop; end;", "LOOP_EXIT"),
        ("procedure p is pragma autonomous_transaction; begin null; end;", "AUTO_TX"),
        ("function f return number is begin return; end;", "RETURN_FORM"),
        ("procedure p is x number; begin x:='1'; end;", "IMPLICIT_TYPE"),
        ("procedure p is begin x:=1;y:=2;z:=3;end; procedure q is begin x:=1;y:=2;z:=3;end;", "DUP_BODY"),
    ]:
        sql.fill(statement)
        page.click("#run")
        assert key in page.text_content("#profile"), key
    sql.fill("create package body demo as procedure f(a number) is begin null; end; procedure f(a date) is begin null; end; procedure caller is begin f(1); end; end;")
    page.click("#run")
    assert "CALLER → F · /1 ?" in page.text_content("#pl")
    example = "select 'from where' from dual /* keep */ where id=null"
    sql.fill(example)
    assert page.locator("#paint .kw").count() == 4
    page.click("#format")
    assert "\n" in sql.input_value() and "'from where'" in sql.input_value() and "/* keep */" in sql.input_value()
    with page.expect_download() as downloaded:
        page.click("#export")
    report = json.loads(downloaded.value.path().read_text())
    assert report["summary"] == {"warning": 1, "review": 0} and report["findings"][0]["severity"] == "warning"
    assert report["findings"][0]["confidence"] == "high"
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
    source = "begin\n  begin\n    update books set title='x' where id=null;\n  end;\nend;"
    sql.fill(source)
    page.click("#run")
    assert page.locator("#gutter span").count() == 5
    assert page.locator("#shade .warning").count() == 1
    assert page.locator("#quality b").count() == 4
    page.fill("#needle", "begin")
    page.click("#later")
    page.click("#later")
    assert page.inner_text("#found") == "2 / 2"
    assert sql.evaluate("q=>q.selectionStart") == source.rindex("begin")
    page.click("#fold")
    page.locator("#reader summary").first.click()
    assert page.locator("#reader summary").count() == 2
    page.wait_for_selector("#reader pre")
    assert sql.input_value() == source
    page.click("#fold")
    page.click("#theme")
    assert page.get_attribute("#theme", "aria-pressed") == "true"
    page.click("#wide")
    page.keyboard.press("Escape")
    assert page.get_attribute("#wide", "aria-pressed") == "false"
    page.locator("#split").press("ArrowRight")
    assert page.locator("#split").input_value() == "60"
    sql.fill("select 1 from dual;\n"*200)
    page.click("#mini")
    assert sql.evaluate("q=>q.scrollTop") > 0
    sql.fill("select * from books where id=null")
    page.click("#cloneTab")
    sql.fill("select * from books where id is null")
    page.click("#compare")
    assert "OL005 1 → 0" in page.inner_text("#diff")
    assert page.locator("#diff .plus").count() == page.locator("#diff .minus").count() == 1
    page.locator("#tabs button").first.click()
    assert sql.input_value().endswith("id=null")
    page.click("#errorTitle")
    division = "select b.price / b.qty,\n b.price / 0, 'x / 0' from books b -- a / 0"
    sql.fill(division)
    page.fill("#logText", "ORA-01476: divisor is equal to zero")
    page.click("#diagnose")
    assert page.locator("#diagnosis mark").all_text_contents() == ["b.price / 0", "b.price / b.qty"]
    for label, expr in [("Literal zero", "b.price / 0"), ("Possible zero", "b.price / b.qty")]:
        page.locator("#diagnosis button").filter(has_text=label).click()
        assert sql.evaluate("q=>q.value.slice(q.selectionStart,q.selectionEnd)") == expr
    assert sql.input_value() == division
    page.click("#lang")
    page.click("#diagnose")
    assert "Явный ноль" in page.inner_text("#diagnosis")
    assert "Возможный ноль" in page.inner_text("#diagnosis")
    page.click("#lang")
    sql.fill("select price / 0.5, price / nullif(qty,0), price / (qty+1) from books")
    page.click("#diagnose")
    assert not page.locator("#diagnosis mark").count()
    sql.fill("SELECT bad_name FROM books")
    page.fill("#logText", "(1, 8) ORA-00904: invalid identifier")
    page.locator("#logText").evaluate("e=>e.dispatchEvent(new InputEvent('input',{inputType:'insertFromPaste'}))")
    assert page.inner_text("#diagnosis mark") == "bad_name"
    assert "Possible correction" in page.locator("#diagnosis details").text_content()
    assert sql.input_value() == "SELECT bad_name FROM books"
    sql.fill("select id,\nfrom books")
    page.fill("#logText", "ORA-06550: line 2, column 2:\nPLS-00103: unexpected token")
    page.click("#diagnose")
    assert page.locator("#diagnosis article").count() == 2
    assert "2:2" in page.locator("#diagnosis strong").last.inner_text()
    page.locator("#diagnosis button").filter(has_text="Trailing comma before clause").click()
    assert sql.evaluate("q=>q.value.slice(q.selectionStart,q.selectionEnd)") == ","
    page.locator("#diagnosis article button").filter(has_text="Reported line").first.click()
    assert sql.evaluate("q=>q.selectionStart") == 12
    assert page.locator("#shade .fault").count() == 1
    sql.fill("select to_number(code) from books")
    page.set_input_files("#logFile", sample("errors.txt", b"ORA-01722: invalid number"))
    page.wait_for_selector("#diagnosis article")
    assert "VALIDATE_CONVERSION(CODE AS NUMBER)" in page.inner_text("#diagnosis")
    page.locator("#diagnosis article button").filter(has_text="Possible TO_NUMBER").first.click()
    assert sql.evaluate("q=>q.value.slice(q.selectionStart,q.selectionEnd)") == "to_number(code)"
    expr = "TO_NUMBER( b.code )"
    original = f"select 'TO_NUMBER(fake)',\n {expr} from books b where b.id = 7 -- TO_NUMBER(nope)"
    sql.fill(original)
    page.click("#diagnose")
    assert page.locator("#diagnosis mark").all_text_contents() == [expr]
    assert "FROM BOOKS WHERE VALIDATE_CONVERSION(CODE AS NUMBER)" in page.inner_text("#diagnosis")
    assert "possible causes" in page.inner_text("#diagnosis")
    page.click("#lang")
    page.click("#diagnose")
    assert "возможные причины" in page.inner_text("#diagnosis")
    page.locator("#diagnosis article button").filter(has_text="Проверить TO_NUMBER").first.click()
    assert sql.evaluate("q=>q.value.slice(q.selectionStart,q.selectionEnd)") == expr
    assert sql.input_value() == original
    page.click("#lang")
    for example in [
        "select to_number(x.code) from books b",
        "select to_number(b.code), to_number(b.price) from books b",
        "select to_number(b.code) from books b join authors a on a.id=b.id",
        "select to_number(b.code, '999') from books b",
        "select 'TO_NUMBER(b.code)' from books b /* TO_NUMBER(b.code) */",
    ]:
        sql.fill(example)
        page.click("#diagnose")
        assert "AS invalid_rows" not in page.inner_text("#diagnosis")
    assert not page.locator("#diagnosis mark").count()
    page.fill("#logText", "PLS-396: строка 1, столбец 3")
    page.click("#diagnose")
    assert "PLS-00396 · 1:3" in page.inner_text("#diagnosis")
    page.click("#errorTitle")
    page.click("#errorTitle")
    sql.fill("insert into t(a,b) select nvl(a,b) from src;")
    page.fill("#logText", "ORA-06550: line 1, column 1\nPLS-00396: mismatch\nORA-06512: line 2")
    page.click("#diagnose")
    assert "Likely first cause · PLS-00396" in page.inner_text("#diagnosis")
    assert "2 ≠ 1" in page.inner_text("#diagnosis")
    for statement, hint in [
        ("select a,b into x from t", "SELECT / INTO"),
        ("select to_date('29.02.2025','dd.mm.yyyy') from dual", "Check date and mask"),
        ("begin execute immediate 'select a, from t'; end;", "Comma before FROM"),
        ("procedure p(a number) is begin p(1,2); end;", "Call / declared"),
    ]:
        sql.fill(statement)
        page.click("#diagnose")
        assert hint in page.inner_text("#diagnosis")
    # Do not jump from a named stack frame into a different object.
    source = "create or replace procedure app.q is\nbegin\n  null;\nend;"
    sql.fill(source)
    page.fill("#logText", 'ORA-06502: character to number conversion error\nORA-06512: at "APP.P", line 3')
    page.click("#diagnose")
    frame = page.locator("#diagnosis article").last
    assert "APP.P" in frame.inner_text() and "Object not verified" in frame.inner_text()
    assert frame.get_by_role("button", name="Reported line", exact=False).count() == 0
    assert "FROM all_source" in frame.inner_text()
    sql.fill(source.replace("app.q", "app.p"))
    page.click("#diagnose")
    frame.get_by_role("button", name="Reported line", exact=False).click()
    assert sql.evaluate("q=>q.selectionStart") == source.index("  null")
    page.fill("#logText", "ORA-01722: invalid number\nORA-03302: invalid string value: ORA-12345")
    page.click("#diagnose")
    assert page.locator("#diagnosis article").count() == 2
    assert "Additional detail" in page.locator("#diagnosis article").last.inner_text()
    assert "ORA-12345" in page.locator("#diagnosis article").last.inner_text()
    statement = "begin execute immediate 'delete from t where id=:x or id=:x' using 1; end;"
    sql.fill(statement)
    page.fill("#logText", "ORA-01008: not all variables bound")
    page.click("#diagnose")
    candidate = page.locator("#diagnosis button").filter(has_text="bind placeholders / USING")
    assert candidate.count() == 1
    assert "2 ≠ 1" in candidate.inner_text() and "Code match" in candidate.inner_text()
    candidate.click()
    assert sql.evaluate("q=>q.value.slice(q.selectionStart,q.selectionEnd)").lower() == "execute"
    page.click("#errorTitle")
    page.click("#planTitle")
    plan = """| Id | Operation | Name | Starts | E-Rows | A-Rows | Buffers | Cost (%CPU) |
| 0 | SELECT STATEMENT | | 1 | | 10 | 50 | 120 (2) |
| 1 |  HASH JOIN | | 1 | 10 | 10 | 50 | 115 (2) |
|*2 |   TABLE ACCESS FULL | PRIVATE_OBJ | 2 | 10 | 2K | 30 | 70 (1) |
| 3 |   NESTED LOOPS | | 1 | 2 | 2 | 20 | 40 (1) |
| 4 |    MERGE JOIN | | 1 | 2 | 2 | 10 | 30 (1) |"""
    page.set_input_files("#planFile", sample("plan.txt", plan.encode()))
    page.wait_for_selector("#tree details")
    assert page.locator("#tree details").count() == 5
    assert page.locator("#tree > details").count() == 1
    assert "A-Rows 2000" in page.inner_text("#tree")
    with page.expect_download() as exported:
        page.click("#planBook")
    with zipfile.ZipFile(exported.value.path()) as z:
        data = b"".join(z.read(path) for path in z.namelist())
        assert b"PRIVATE_OBJ" not in data and b"ROWS" in data and b"MERGE JOIN" in data
    page.fill("#planText", "invalid")
    page.click("#planRun")
    assert page.is_disabled("#planBook")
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

    page.goto((root / "docs/errors.html").as_uri())
    assert page.locator("article").count() == 100
    for term, code in [("01722", "ORA-01722"), ("pls-396", "PLS-00396"), ("LISTAGG", "ORA-01489")]:
        page.fill("#search", term)
        assert page.locator("article:visible h2").all_text_contents() == [code]
    page.fill("#search", "несуществующийкод")
    assert page.is_visible("#none")
    browser.close()
