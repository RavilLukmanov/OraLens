![OraLens — Local review for Oracle SQL](assets/banner.svg)

![v1.3.0 · Python 3.9+ · Apache 2.0 · Offline](assets/badges.svg)

# OraLens

**Find the likely source of an Oracle error offline.** Paste SQL or PL/SQL and the Oracle error stack. Jump to the suspected expression and check the suggested next step. Desktop can use a local schema export. No database connection or cloud service is required.

[![Try Online — open the SQL reviewer](assets/try-online.svg)](https://ravillukmanov.github.io/OraLens/review.html)

![ORA-01722 walkthrough with synthetic prices](docs/ora01722.gif)

OraLens is an independent project and is not affiliated with Oracle Corporation.

![PyPI downloads per month](https://img.shields.io/pypi/dm/oralens) ![GitHub stars](https://img.shields.io/github/stars/RavilLukmanov/OraLens) ![PyPI version](https://img.shields.io/pypi/v/oralens)

## Related project: SQL Optimizer

[SQL Optimizer](https://github.com/RavilLukmanov/SQL-Optimizer) is a companion offline workbench for exploring conservative rewrite hypotheses, comparing pasted execution plans and running fixed synthetic DuckDB experiments. Use OraLens for static SQL and PL/SQL review, error diagnosis, editor and CI workflows. The synthetic experiments do not measure actual Oracle performance or prove query equivalence.

## Install the [CLI from PyPI](https://pypi.org/project/oralens/)

```sh
python -m pip install oralens
oralens example.sql
```

Save your own SQL as example.sql first. Try the [100 Oracle error explanations](https://ravillukmanov.github.io/OraLens/errors.html) or the [VS Code preview](vscode/README.md).
Monthly package downloads include automated installs.

[Try Online](https://ravillukmanov.github.io/OraLens/review.html) · [Русская версия](https://ravillukmanov.github.io/OraLens/ru.html) · [Watch 25 seconds](https://ravillukmanov.github.io/OraLens/demo.mp4) · [Give feedback](https://github.com/RavilLukmanov/OraLens/issues/new?template=05-first-review.yml)

[Find the bug in three SQL queries](https://ravillukmanov.github.io/OraLens/review.html#quiz). See which rows disappear with NULL, NOT IN and LEFT JOIN. Your editor stays untouched.

[Try a NULL comparison](https://ravillukmanov.github.io/OraLens/review.html#OL005). Click **Show after** to see why the warning disappears with `IS NULL`. Use **Show before** to compare the original query.

## Find the failing conversion

Paste a query into Online and open **Explain Oracle errors**. Enter `ORA-01722` to highlight possible conversions and inspect a diagnostic query. You choose whether to run it in your own test environment.

Online offers 25 pattern checks and 100 error explanations. Try [four before/after pairs](docs/examples.sql) or [compare editions](https://ravillukmanov.github.io/OraLens/compare.html). [Roadmap](ROADMAP.md) · [First contributions](CONTRIBUTING.md)

[Reproduce the 1,000-query benchmark](benchmarks/README.md) · [Walk through four Oracle errors](docs/diagnostic-demo.md)

## Desktop and CLI

Review Oracle SQL and PL/SQL locally before running it. Trace dependencies, compare pasted execution plans and investigate risky predicates without connecting to Oracle.

**OraLens 1.3.0** includes 35 SQL and PL/SQL checks. Thirty run without a schema. Choose **Releases** for Windows x64 or Apple silicon. Use the Python source for other systems.

[First-run guide](DESKTOP.md) · [Release notes](RELEASE.md) · [Five-minute walkthrough](CANDIDATE.md)

## Try a review in two minutes

From the repository root with Python 3.9+ run

```sh
python3 core/oralens.py core/demo.sql
```

Look for **OL001** on the first statement. An unavailable History book passes this filter because AND binds more tightly than OR.

```sql
WHERE category = 'History' OR category = 'Science' AND available = 1
```

If availability applies to both categories, group them as in the second statement.

```sql
WHERE (category = 'History' OR category = 'Science') AND available = 1
```

The second statement has no OL001 warning. If History books should always pass, keep that behavior and group the Science branch explicitly. Only the author can confirm the intent.

[Interactive example](docs/index.html) · [Audit and release status](AUDIT.md)

Open the downloaded HTML file locally to toggle grouping and compare matching rows. The example uses three fixed records and runs offline.

[Desktop guide](DESKTOP.md) · [Rule reference](core/README.md) · [Sample SQL](core/demo.sql)

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md) · [Development checks](PREFLIGHT.md)

## Review SQL in pull requests

Follow the [GitHub Action setup](ACTION.md) to annotate changed SQL files. Reviews are advisory by default. The action is available on main after the first Desktop release.

## Execution Plans on main

Choose **Execution Plans → Load sample plans** in Desktop. Expand an operation, switch between the two sample plans and inspect changes in access paths and join methods. To use your own data, paste a plain-text DBMS_XPLAN operation table into Plan A and optionally a second one into Plan B.

![Two synthetic execution plans with row estimates and operation counts](assets/plans.jpg)

The [Desktop guide](DESKTOP.md#execution-plans) explains the row ratios and limits.

## Dependency Explorer on main

Run Desktop from source. Choose **Dependencies → Open example** to explore a synthetic Oracle package. Follow the flow from DEMO.BOOKS through two CTEs to the reporting routine. Filter by operation or click a reference to select its location in the editor.

![OraLens dependency map with reads, writes and possible calls](assets/dependencies.jpg)

See [scope and limitations](DESKTOP.md#dependencies) and the [sample package](core/dependencies.sql). No schema or Oracle connection is required.

## PL/SQL review on main

Open [plsql_review.sql](core/plsql_review.sql) in Desktop or run `python3 core/oralens.py core/plsql_review.sql`. The example demonstrates a local variable with no references, a commit inside a loop and a silent exception handler. No schema is needed.

For a second exercise, open [plsql_loop.sql](core/plsql_loop.sql). Check the unused input on line 3, the repeated SELECT on line 8 and the literal zero divisor on line 9. These examples are for static review only.

## Performance review on main

Open [performance.sql](core/performance.sql) with the sample schema. Expect one review hint per statement. These hints identify questions for plan review. They do not measure execution time or validate an optimization.

## Run OraLens 1.3.0

Open **Releases** on the repository page. Download the Windows x64 or macOS Apple silicon ZIP and extract the whole folder. Launch `OraLens.exe` on Windows or `OraLens` on macOS. Leave the console open while reviewing SQL. Press Ctrl+C to stop.

The packages are unsigned. For Intel Macs, Linux or systems that restrict unsigned programs, use the Python instructions below. See [build instructions](BUILD.md) and [release history](CHANGELOG.md).

## Run from source

Choose **Code → Download ZIP**, extract the archive and open a terminal in the folder containing `desktop.py`. If you prefer Git, copy the HTTPS address from **Code → Local** and pass it to `git clone`.

```sh
python3 desktop.py
```

On Windows, use `py -3` in place of `python3`. If the browser does not open, copy the local URL printed by the terminal. Keep the terminal open while using the editor. Press Ctrl+C in the terminal to stop the server.

The [SQL Health dashboard](DESKTOP.md#sql-health) summarizes warnings and review items. Filter by severity and rule, then choose **HTML** for an offline report with every finding or **Export JSON** for the full diagnostic messages.

The built-in example shows two findings. Click **OL004** to jump to the filter that removes authors without an available book. Click **OL005** to see why comparing a column to NULL with an equals sign misses rows.

The screenshot below shows the 0.1.0 interface. Current source runs 30 of 35 rules without a schema.

![OraLens showing a filtered LEFT JOIN and a NULL comparison in the demo editor](assets/review.jpg)

### Trace a column

Load the sample schema under **Import Data**. Open [lineage.sql](core/lineage.sql) and choose **Analyze SQL → Column sources**. The output alias `v.caption` traces through an inline view and a CTE to `DEMO.BOOKS.TITLE`.

![Three references traced to DEMO.BOOKS.TITLE](assets/lineage.jpg)

### Try a schema-aware check

1. Choose **Import Data → Load Sample Schema**. The built-in catalog contains five columns in two tables.
2. In **Schema Explorer**, search for `AUTHOR_ID`. Notice that BOOKS allows NULL in this column and AUTHORS does not.
3. Choose **Open sample NOT IN query**. Expect one OL002 warning at line 3. The second query selects a non-nullable column.
4. Choose **Import Data → Remove Schema** and run **Analyze SQL** again. OL002 is now skipped because the column definitions are unavailable.

<details>
<summary>View Schema Explorer</summary>

![Schema Explorer with synthetic column definitions for AUTHORS and BOOKS](assets/schema.jpg)

</details>

<details>
<summary>Preview the formatter</summary>

In Example.sql, clear the selection and choose **Format SQL → Format Entire File**. Choose **Open in new tab** to keep the original text.

![SQL Formatter preview of both example statements](assets/format.jpg)

</details>

## What a review catches

Suppose a report should list all authors and show available books where possible.

```sql
SELECT a.author_id, b.title
FROM demo.authors a
LEFT JOIN demo.books b ON b.author_id = a.author_id
WHERE b.available = 1;
```

The WHERE filter drops authors with no available book. If every author should appear, move the availability test into the join condition.

```sql
SELECT a.author_id, b.title
FROM demo.authors a
LEFT JOIN demo.books b ON b.author_id = a.author_id
                      AND b.available = 1;
```

Both queries can be intentional. OraLens points to the condition so you can decide which result the report needs.

| Rule | Review question | Reproducible example |
| --- | --- | --- |
| OL001 | Do AND and OR group the filters as intended? | [Grouping](core/demo.sql) |
| OL002 | Can a NOT IN subquery return NULL? | [Subquery](core/not_in.sql) and [column definitions](core/columns.csv) |
| OL003 | Does the date range exclude part of the final day? | [Date range](core/date_range.sql) |
| OL004 | Does a WHERE filter discard unmatched LEFT JOIN or (+) rows? | [Join](core/left_join.sql) · [Groups](core/grouped_joins.sql) |
| OL005 | Should a comparison with NULL use IS NULL or IS NOT NULL? | [NULL comparison](core/null_comparison.sql) |
| OL006 | Is the column missing from the catalog? | [Column checks](core/column_validation.sql) |
| OL007 | Does the column occur in multiple sources? | [Column checks](core/column_validation.sql) |
| OL008 | Is the table qualifier undeclared? | [Column checks](core/column_validation.sql) |
| OL009 | Function applied to a filtered column | [Access path review](core/plan_review.sql) |
| OL010 | Text compared to numeric literals or columns | [Conversion checks](core/oracle_review.sql) |
| OL011 | Leading LIKE wildcard | [Performance review](core/performance.sql) |
| OL012 | Explicit CROSS JOIN or unfiltered comma list | [Cartesian examples](core/oracle_review.sql) |
| OL013 | DISTINCT on an ungrouped aggregate | [Performance review](core/performance.sql) |
| OL014 | Is the local variable referenced? | [PL/SQL](core/plsql_review.sql) |
| OL015 | Does WHEN OTHERS silently exit with NULL, RETURN or ROLLBACK? | [Exception examples](core/oracle_review.sql) |
| OL016 | Is a commit inside a loop intentional? | [PL/SQL](core/plsql_review.sql) |
| OL017 | Does a SQL statement or inner cursor query need to run in every iteration? | [Routine](core/plsql_loop.sql) |
| OL018 | Is the divisor a literal zero? | [Routine](core/plsql_loop.sql) |
| OL019 | Is an input parameter referenced? | [Routine](core/plsql_loop.sql) |
| OL020 | Could a grouped or combined SELECT INTO return multiple rows? | [Procedure](core/plsql_dynamic.sql) |
| OL021 | Does EXECUTE IMMEDIATE concatenate SQL text? | [Procedure](core/plsql_dynamic.sql) |
| OL022 | Can any OR alternative satisfy the surrounding AND filters? Also checks numeric lists and date bounds. | [Conditions](core/constraints.sql) · [Grouped filters](core/grouped_conflicts.sql) |
| OL023 | Is a condition repeated or implied by another? | [Conditions](core/constraints.sql) |
| OL024 | Does a scalar NOT IN list contain NULL? | [Conditions](core/constraints.sql) |
| OL025 | Are comma-separated sources disconnected, including legacy (+) joins? | [Missing join](core/disconnected.sql) |
| OL026 | Does UPDATE or DELETE omit WHERE or use an always-true filter? | [DML scope](core/dml_scope.sql) |
| OL027 | Could an aggregate denominator be zero? | [Possible zero aggregate divisor](core/aggregate_division.sql) |
| OL028 | Can an ungrouped aggregate supply NULL to NOT IN? | [Nullable aggregate in NOT IN](core/aggregate_not_in.sql) |
| OL029 | Are both UNION branches already distinct and separated by numeric tags? | [Duplicate removal across tagged branches](core/tagged_union.sql) |
| OL030 | Does a scalar aggregate depend on the outer row? | [Correlated scalar aggregate](core/scalar_review.sql) |
| OL031 | Does the output retain every GROUP BY key? | [DISTINCT over complete grouping keys](core/grouped_distinct.sql) |
| OL032 | Does an exception handler replace the error with a fixed result? | [Fixed status in WHEN OTHERS](core/handler_status.sql) |
| OL033 | Is a locally opened cursor missing a later CLOSE? | [Explicit cursor without a visible CLOSE](core/cursor_scope.sql) |
| OL034 | Are both zero-row and multiple-row outcomes handled? | [Review SELECT INTO exceptions](core/select_scope.sql) |
| OL035 | Is a function or scalar aggregate repeated in the SELECT list? | [Repeated outputs](core/plan_review.sql) |

The [documentation tests](core/test_documentation.py) check each example above against its rule with and without the sample catalog. They use static analysis only. Run them with `python3 -m unittest discover -s core -p test_documentation.py`.

## Use the command line

For Windows-1251 SQL files use `python3 core/oralens.py report.sql --encoding cp1251`. The default is UTF-8 with an optional BOM. Desktop and CSV imports still require UTF-8.

Run these commands from the repository root. The first example flags OL001 at line 6, column 3. The second flags OL002 at line 3, column 19.

```sh
python3 core/oralens.py core/demo.sql
python3 core/oralens.py core/not_in.sql --metadata core/columns.csv
```

Thirty rules work from SQL alone. OL002, OL006–OL008 and OL010 need column definitions. In Desktop, choose **Import Data → Load Sample Schema → Open sample NOT IN query** to try it. For your own schema, import column definitions rather than table records. CSV works with the standard library. XLSX requires `python3 -m pip install openpyxl` in the same Python environment.

## Scope and privacy

- Core uses targeted pattern checks. It can miss issues or flag intentional SQL. A clean report does not establish correctness. OraLens never compiles PL/SQL or executes queries. It reviews [constant dynamic SQL](core/dynamic_review.sql) in EXECUTE IMMEDIATE and OPEN FOR when the SQL text can be recovered.
- **Dynamic SQL preview** highlights unknown concatenated operands and reviews [synthetic test values](core/dynamic_preview.sql) separately. See the [Desktop walkthrough](DESKTOP.md#try-runtime-values).
- **Find and replace** supports literal text and regular expressions in the active tab.
- **Snippets** inserts Oracle examples or personal templates and supports local JSON import and export.
- **Complete** suggests tables and columns from the loaded schema and resolves supported query aliases.
- **Outline** jumps to statements, CTEs and PL/SQL declarations.
- **Bookmarks** marks lines separately in each open SQL tab.
- **Column lineage** maps SELECT outputs to catalog columns and identifies unresolved expressions.
- **SQL complexity** breaks down structural scores by SELECT statement.
- **Compare SQL** compares lines, including whitespace. **Format SQL** supports [nested SELECTs, simple CTEs and CASE](core/format_nested.sql). See the [Desktop guide](DESKTOP.md) for limits and unsupported constructs.
- Desktop sends text to a Python process bound to the local loopback interface. It does not execute SQL. Uploaded schema files are temporarily written to disk. Browser extensions may access the editor. Exported JSON can include object names.
- Use only synthetic examples in public reports. Keep private SQL, column exports, screenshots and credentials outside the repository.

## Run the tests

Run `python3 core/test_corpus.py` for a breakdown by category. The [synthetic corpus](core/corpus.py) contains 500 pairs covering all 35 rules. Each pair includes a query expected to produce a specific finding and a control expected to produce none. The suite compares the full list of rule codes, including duplicates. It reports exact matches per case and counts extra and missed findings separately.

There are 50 cases each for joins, NULLs, dates, logical conditions, subqueries and window functions, plus 100 PL/SQL cases, 60 constraint cases and 40 grouped outer join cases. Window cases check how surrounding rules interact with analytic expressions. The tests use [sample metadata](core/columns.csv) and do not execute SQL. These template-based checks measure regressions on known inputs. They cannot estimate accuracy on independent workloads.

The **OraLens tests** workflow runs on pushes and pull requests. For pushes to `main` and `release/**`, **Package OraLens** runs the same matrix. Each native archive is built on its test runner when packaging is required. It checks Python 3.13 with XLSX support on Linux, macOS and Windows, plus Python 3.9 without optional packages on Linux. See **Actions** for individual results.

```sh
python3 -m unittest discover -s core -v
python3 -m unittest test_desktop -v
```

The Excel test is skipped when openpyxl is unavailable. Desktop tests use a temporary loopback server and do not require a live Oracle instance.

## Report a problem

For a suspected vulnerability, follow the [security policy](SECURITY.md) before posting anything publicly.

For ordinary bugs, choose **Issues → New issue** in this repository. Include a minimal synthetic query, expected and actual findings, Python version and operating system. For Desktop issues include the browser version. For OL002, OL006–OL008 and OL010 include only the synthetic column definitions needed to reproduce the result.

## License

OraLens is distributed under the [Apache License 2.0](LICENSE).
