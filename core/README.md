# OraLens Core · first preview

Core reviews SQL locally without executing it or contacting a database.
[OraLens Desktop](../DESKTOP.md) displays the same findings in a local browser editor.

From the repository root with Python 3.9+ (no packages required):

```sh
python3 core/oralens.py core/demo.sql
python3 -m unittest discover -s core -v
```

## OL001 · Mixed AND and OR in conditions

Expect one warning at line 6, column 3. Imagine an unavailable History
book. The first query includes it because AND binds more tightly than OR.
The second query excludes it. Either query might be intentional, so Core
never rewrites it. Try grouping the two categories in the first query
and rerun the analyzer. Expect no warnings.

Import `analyze(sql)` from oralens.py to get a list of findings with a
code, one-based line and column, and an English message.

OL001 checks WHERE, JOIN ON, HAVING, searched CASE WHEN and PL/SQL IF or ELSIF conditions. Each parenthesized group and nested query has its own operator scope. The AND inside BETWEEN separates its bounds. A warning identifies the first switch between logical AND and OR in a group.

For example, `a = 1 OR b = 2 AND c = 3` means `a = 1 OR (b = 2 AND c = 3)`. The explicit grouping suppresses OL001. Moving the parentheses to `(a = 1 OR b = 2) AND c = 3` changes the condition. Complex Oracle syntax can produce missed or incorrect warnings.

Use synthetic examples only in public reports. Include expected and actual
warnings and your Python version. Never attach production SQL or data.

## Offline column metadata

Run from the repository root:

```sh
python3 core/metadata.py core/columns.csv
# Optional Excel support
python3 -m pip install openpyxl
python3 core/metadata.py columns.xlsx
```

The example reports 1 schema, 2 tables, 5 columns and 2 nullable columns.
To try Excel, open columns.csv and save it as columns.xlsx in the project
root. Use trusted local files only. Keep real exports outside the repository.

Export the following fields as plain text in the first worksheet or a UTF-8
CSV (comma, semicolon or tab). Header order is flexible. Extra fields are
ignored. Preserve identifier case. NULLABLE must be Y or N.

```sql
SELECT owner, table_name, column_name, data_type, nullable
FROM all_tab_columns
WHERE owner = 'DEMO'
ORDER BY table_name, column_id;
```

From the core directory, call `from metadata import load_metadata`, then
`load_metadata("columns.csv")[("DEMO", "BOOKS", "AUTHOR_ID")].nullable`.
The catalog lives in memory only. OL001 does not use it. Indexes and
constraints are outside this preview.

## OL002 · Nullable NOT IN subquery

Run from the repository root:

```sh
python3 core/oralens.py core/not_in.sql --metadata core/columns.csv
```

Expect one OL002 warning at 3:19 for DEMO.BOOKS.AUTHOR_ID.
The second query projects a non-nullable column. A nullable declaration
does not prove that any row contains NULL. Check the data and intended
handling of outer NULLs before changing the predicate.

Pass a CSV or XLSX export via --metadata or call analyze(sql, catalog).
Without a catalog OL001, OL003–OL005, OL009 and OL011–OL035 run. OL002 recognizes a single bare column
from one table, optionally with DISTINCT, schema and alias. Unqualified
tables must have exactly one owner in the export. Use schema-qualified
names for reliable lookup. Grouped WHERE predicates support direct comparisons and IS NULL / IS NOT NULL. NULLs are excluded by proven direct comparisons on the projected column (numeric literal or bind, including reversed comparisons); each OR branch must exclude NULL to establish a complete guard. An inner EXISTS cannot prove non-nullability of the projected column. A direct NVL equality with the same simple fallback may still admit a projected NULL. Unknown expressions, unproved NOT conditions and joins are not inferred; the candidate filter is limited to 2,048 tokens.
OL002 tracks simple WITH declarations in order, including optional column lists.
A CTE hides its own name inside its body and in subsequent queries in scope.
A nested declaration expires at its closing scope. Explicit schema names bypass
CTE lookup. Quoted CTE names and unsupported headers conservatively disable
unqualified lookup in the affected scope. OL002 does not infer CTE nullability.

For example, with the demo catalog this produces one OL002 warning. Rename
the CTE from extra to books and the warning disappears.

```sql
WITH extra AS (SELECT 1 AS author_id FROM dual)
SELECT 1 FROM dual
WHERE 1 NOT IN (SELECT author_id FROM books);
```

Synonyms and quoted identifiers remain unsupported.

## OL003 · Inclusive date ranges ending at midnight

Run `python3 core/oralens.py core/date_range.sql` from the repository root.
Expect one OL003 warning at 3:19. The first predicate includes exactly
midnight on December 31 but excludes that afternoon. The second includes
the whole month and excludes January 1.

This advisory assumes the goal is full calendar days. Ignore it for
midnight-only data or an intentional midnight cutoff. This preview targets
simple unquoted columns with BETWEEN or <= and explicit ANSI DATE literals or TO_DATE constants. Supported masks include YYYY-MM-DD and DD.MM.YYYY or DD.MM.RRRR with matching dot, slash or dash separators. Binds, implicit formats and arithmetic are outside this check.

## OL004 · Outer joins filtered in WHERE

The check also recognizes direct Oracle (+) markers. For `a.id=b.id(+) and b.flag=1`, review whether the flag predicate should exclude unmatched rows.

Run python3 core/oralens.py core/left_join.sql from the repository root.
Expect one warning at 5:7. An author without an available book disappears
from the first result and remains in the second with a NULL title.
Moving a predicate changes the result. Check the intended behavior first.

Try [grouped_joins.sql](grouped_joins.sql). Expect OL004 on lines 4 and 9. The last query explicitly retains unmatched rows.

The check reports one finding per affected alias in a supported SELECT block. For AND, a single required comparison can reject unmatched rows. For OR, every alternative must reject unmatched rows for the same alias. Explicit groups, NOT and reversed comparisons are supported. Predicates carrying (+), including parenthesized ones, are treated as part of the join. A negated IN subquery is not assumed to reject NULL because an empty subquery may admit it. The location points to the first relevant column. Inspect the complete condition before changing it.

Each supported SELECT block has its own aliases; unrelated EXISTS subqueries and ordinary WITH clauses do not suppress a direct filter in the outer query. Compound SELECT branches are skipped; a separate SELECT block surrounding a compound subquery is still reviewed. It does not infer arbitrary function behavior, CASE results or quoted names. Absence of OL004 does not prove that all unmatched rows survive.

## OL005 · Direct comparisons with NULL

Direct equality, inequality, ordered comparisons and LIKE against literal NULL are advisory. Ordered and LIKE tests do not imply a safe automatic rewrite.

Run python3 core/oralens.py core/null_comparison.sql from the repository root.
Expect one OL005 warning at 3:17. The first predicate never evaluates to TRUE,
even when author_id is NULL. The second selects books without an author.

The scanner checks =, <> and != with a literal NULL on either side in simple
WHERE, ON, HAVING, CASE WHEN, IF and ELSIF conditions. It ignores UPDATE assignments. It does not
evaluate expressions, infer bind values or parse PL/SQL control flow.

## OL006–OL008 · Direct SELECT column checks

Run from the repository root with the synthetic catalog.

```sh
python3 core/oralens.py core/column_validation.sql --metadata core/columns.csv
```

| Code | Location | Reason | Suggested edit for this example |
| --- | --- | --- | --- |
| OL006 | 1:8 | TITEL is absent from the loaded BOOKS columns. | b.title |
| OL007 | 2:8 | Both tables expose AUTHOR_ID. | b.author_id |
| OL008 | 3:8 | X is not a declared table alias. | a.name |

The analyzer checks direct SELECT items in simple query blocks. This includes
CTEs and inline views when all projected columns have distinct labels and
resolve to individual catalog columns. It skips these rules
without a catalog or when a local table cannot be resolved. Nested blocks can refer
to outer names, so missing bare columns and unknown qualifiers are suppressed there.
Natural joins, USING joins, wildcards, quoted identifiers and expressions are outside
the supported subset. A partial or stale catalog can produce misleading results.
Verify the schema before changing SQL. No Oracle statement is executed.

## OL009–OL013 · Performance review

Run `python3 core/oralens.py core/performance.sql --metadata core/columns.csv`.
The five statements each trigger one hint. Omit the CSV to skip OL010.
These checks apply to flat SELECT statements. Nested SELECTs, CTEs and set operations are skipped.

| Rule | Recognized form | What to verify |
| --- | --- | --- |
| OL009 | TRUNC, LOWER, UPPER, TRIM, LTRIM, RTRIM, TO_NUMBER, TO_CHAR, ABS, ROUND, SUBSTR or NVL on a direct WHERE column, including up to two simple literal or bind arguments | Check the actual access path and any matching function-based index. Simple reversed comparisons are also recognized; reversed NVL requires a qualified field belonging to a single resolved FROM relation. A function on a bind alone is not a finding. |
| OL010 | Character and numeric values in a single-table WHERE or direct two-table JOIN / qualified WHERE comparison, including numeric columns compared with suspicious character literals and single-table character columns compared with all-numeric IN lists or BETWEEN bounds | Confirm whether the intended comparison is numeric or textual. Verify the export, values and NLS settings before changing types. Ordinary numeric text and empty text on numeric columns are excluded to avoid noisy findings. |
| OL011 | A direct LIKE predicate starting with % or _ in a simple quoted pattern | A prefix-only search changes matches. Binds, concatenations and ESCAPE clauses are skipped. |
| OL012 | Explicit CROSS JOIN or a simple comma-separated list of tables without WHERE | Check whether every row combination is intentional. This rule does not prove a missing join predicate. |
| OL013 | SELECT DISTINCT with one COUNT, SUM, AVG, MIN or MAX and no GROUP BY | Check the outer DISTINCT. DISTINCT inside COUNT is a different operation. |

All five are review suggestions. OraLens has no execution statistics, index inventory or Oracle session. Compare results and actual plans in your own environment. Strict CI counts these hints as findings.

## OL014–OL016 · PL/SQL review

Run `python3 core/oralens.py core/plsql_review.sql`. The demo is synthetic. OraLens reads the source without executing it or connecting to Oracle.

| Position | Rule | Review question |
| --- | --- | --- |
| 2:5 | OL014 | Is the scalar local needed? Inspect initializer side effects before removing its declaration. |
| 7:9 | OL016 | Should each iteration commit independently? Check partial completion and restart requirements before changing transaction boundaries. |
| 10:5 | OL015 | Should this catch-all handler discard every exception? Check how failures reach the caller. |

The scanner tracks completed DECLARE and BEGIN blocks, local routines, CASE and LOOP boundaries. A local routine starts with its own loop depth. A nested anonymous block inherits the surrounding loop. Comments and string contents do not trigger rules.

OL014 checks unquoted locals declared with common built-in scalar types. An assignment counts as a reference. A nested declaration or routine parameter can hide an outer name. Matching identifiers in SQL can hide an unused variable. Parameters themselves, package globals, constants, custom types, %TYPE and %ROWTYPE declarations are outside this rule.

OL015 checks final WHEN OTHERS handlers containing NULL, bare RETURN or a plain ROLLBACK, including ROLLBACK followed by NULL or bare RETURN. OL016 reports explicit commits in a loop, including those in conditional branches. It does not infer commits inside called routines or suggest moving a commit automatically. These are lexical checks. Dynamic SQL, conditional compilation and full control flow are outside their scope.

## OL017–OL019 · Repeated SQL, division and routine inputs

Run `python3 core/oralens.py core/plsql_loop.sql` without a schema. The synthetic procedure is intended for analysis only.

| Position | Rule | What to check |
| --- | --- | --- |
| 3:5 | OL019 | The input P_NOTE is never referenced. Check callers and public signatures before changing a parameter. |
| 8:9 | OL017 | SELECT runs inside a loop. Review expected iterations and whether grouping or batching preserves the result. |
| 9:38 | OL018 | The divisor is a literal zero. Decide which result is appropriate for the zero case. |

OL017 looks for direct SELECT, INSERT, UPDATE, DELETE and MERGE statements at common statement boundaries inside completed loops. A cursor FOR header is outside its own loop body. Nested SELECTs within a statement and MERGE branches do not produce separate notices. WITH-prefixed statements, OPEN c FOR SELECT and inline cursor FOR queries inside an existing loop are checked. Calls, dynamic SQL, FORALL and labels are outside this check. A finding does not establish a performance problem.

OL018 also runs on standalone SQL. It recognizes decimal zero literals, optionally signed or wrapped in one pair of parentheses. It does not evaluate variables, binds, arithmetic or path reachability. A slash on its own line is treated as a script separator. Verify the execution path before changing the expression.

OL019 reviews unquoted formal parameters with implicit or explicit IN mode in completed routines. OUT and IN OUT are excluded. Name matching is lexical. Shadowing by local declarations or routine parameters is tracked, but same-named SQL columns can hide a missing reference. Forward declarations and package specifications alone do not trigger this rule.

## OL020–OL021 · Single-row fetches and dynamic SQL

Review [the example procedure](plsql_dynamic.sql) without executing it. Expect OL020 on line 4 and OL021 on line 5.

- OL020 marks a direct SELECT INTO with top-level GROUP BY or UNION. Check whether more than one group or row can reach the target. BULK COLLECT, top-level ROWNUM or FETCH, and grouping inside subqueries are skipped. This check does not infer uniqueness, inspect handlers or cover every source of TOO_MANY_ROWS.
- OL021 marks concatenation in the SQL expression of EXECUTE IMMEDIATE. Use binds for values and check dynamic identifiers against an allowlist. Concatenation inside a string literal or a USING argument is ignored. The check does not trace previously assembled strings or prove that input is unsafe.

Both checks require a completed PL/SQL block. They are review prompts and do not compile or run the input.

## OL022–OL024 · Conflicting and redundant conditions

Run `python3 core/oralens.py core/constraints.sql` without a schema. The three statements produce one finding each.

| Rule | Location | Reason |
| --- | --- | --- |
| OL022 | 3:33 | No value can be both greater than 100 and at most 100. |
| OL023 | 7:33 | A value greater than 100 already exceeds 50. |
| OL024 | 11:29 | A scalar NOT IN comparison against a list containing NULL returns FALSE or UNKNOWN. |

OL022 also checks scalar numeric IN lists with up to 64 distinct values. For example, `id IN (1, 2) AND id > 2` conflicts, while `id IN (1, 2) AND id >= 2` allows 2. Multiple lists in the same AND branch must share at least one possible value. Larger lists and lists containing binds, strings, NULL, expressions or subqueries are skipped as a whole.

OL022 and OL023 also compare valid Gregorian `DATE 'YYYY-MM-DD'` literals. For example, `d >= DATE '2024-03-01' AND d < DATE '2024-02-29'` conflicts. A strict interval between consecutive midnights can still contain times within the day. These checks never compare numeric endpoints against dates.

Two-argument `TO_DATE` calls can be combined with DATE literals or used on both sides of BETWEEN. OraLens assumes the Gregorian calendar and accepts literal dates with matching separators and four-digit years. Supported masks are `YYYY-MM-DD`, `DD.MM.YYYY` and `DD.MM.RRRR`, with slash and hyphen variants for both day-first masks. Two-digit years, invalid dates, bare strings, binds, date arithmetic and session-dependent formats are skipped.

```sql
-- OL022: the lower bound is later than the upper bound.
WITH sample AS (SELECT DATE '2026-11-15' AS published_at FROM dual)
SELECT * FROM sample
WHERE published_at >= TO_DATE('01.12.2026', 'DD.MM.RRRR')
  AND published_at < DATE '2026-11-01';
```

OL022 and OL023 compare stable unquoted names within one AND branch. They handle direct decimal literals up to 38 characters, reversed comparisons, BETWEEN and explicit NULL tests. Numeric checks assume exact comparisons. Check implicit conversions, floating-point rounding and the actual type before editing. A warning on a branch does not mean the entire query returns no rows. The reported position marks where the relationship became apparent. Either predicate could be the one to change.

### Grouped alternatives

Run `python3 core/oralens.py core/grouped_conflicts.sql`. The [first query](grouped_conflicts.sql) reports OL022 at 4:3 because neither alternative permits book 1. The second query allows book 1 and stays quiet. Both orders of the AND operands work.

OL022 can combine multiple OR groups in a conjunction. It reports the outer AND only if all alternatives conflict. An unresolved alternative such as `x = :v` cannot prove a conflict on its own. Local warnings still apply inside individual branches. Group analysis skips incomplete proofs after 64 alternatives per group or 2,048 total node visits and predicate replays per condition.

Nested queries and CASE arms are checked separately. General negations, other functions, bind values and string comparisons are skipped. Redundancy is reported at most once per name per branch. Overlapping ranges may require both predicates. OL024 covers explicit scalar NULL list members. OL002 separately reviews nullable columns in subqueries using metadata. Neither check rewrites SQL.

## OL025 · Disconnected FROM sources

Run `python3 core/oralens.py core/disconnected.sql`. The [first query](disconnected.sql) filters books but pairs each qualifying book with every author. OL025 points to the first disconnected source at line 3, column 20. The second query connects both aliases and stays quiet. No catalog is required.

For flat SELECTs with comma-separated tables and a WHERE clause, each direct comparison between qualified columns links two aliases. Indirect connections count. Two separate groups still trigger one finding even if each group has internal joins. Check the intended relationship before editing. A connected graph cannot establish that the join keys are correct.

The check accepts simple AND-separated comparisons, literal and bind filters, and qualified IS NULL or IS NOT NULL tests. It skips ambiguous or unsupported syntax such as OR, functions, unqualified columns, nested queries, grouped predicates and mixed JOIN syntax. A single (+) marker on a direct join edge is supported. OL012 handles explicit CROSS JOIN and simple comma lists without WHERE.

Browser OL022/OL023 checks use exact bounded numeric decimals, simple qualified or unqualified fields, NULL tests, numeric IN lists and grouped AND/OR. Date reasoning and other unsupported expressions are not inferred by the browser. The browser OL025 check walks all connected components of a supported flat comma join. A redundancy location identifies where the relationship was detected, not necessarily the weaker predicate to remove. Inspect both predicates. Neither engine is a full Oracle parser, and corpus parity does not guarantee agreement for all SQL.

## OL026 · Unrestricted data change

Review [dml_scope.sql](dml_scope.sql) using `python3 core/oralens.py core/dml_scope.sql`. Never execute the sample against a database. Lines 2 and 3 lack a WHERE clause. A filter inside a scalar subquery does not restrict the outer target. Verify which rows should change before running DML.

Supported targets are ordinary static UPDATE and DELETE statements on ordinary tables with optional schema and alias, including double-quoted identifiers. Simple statements inside PL/SQL bodies are covered, including FORALL with a range or INDICES/VALUES OF prefix. MERGE actions, quoted dynamic SQL and inline view targets are not treated as ordinary static DML; the Python dynamic SQL reviewer may analyze literal SQL separately. A loop can trigger both OL017 and OL026 because they describe different risks. Separate PL/SQL units with a slash on its own line. Full-table cleanup may be intentional. Names suggesting staging or a later refill do not establish transactional safety, so the warning remains advisory in these cases. No warning does not guarantee a safe row count.

OL026 also flags filters proved true by direct comparisons of signed integers with up to 15 digits. AND requires both sides to be proved true. OR requires one. Lines 10 and 11 in the example trigger the rule. Lines 14 and 15 stay quiet. In particular, `WHERE 1=1 AND book_id=:id` still limits the update. A self-comparison such as `book_id=book_id` can exclude NULLs. Subqueries, CASE, comma lists and more complex expressions can prevent a proof.

## OL027 · Possible zero aggregate divisor

Review [aggregate_division.sql](aggregate_division.sql). The slash at 2:12 marks a possible zero divisor. A direct SUM or AVG can be zero. COUNT can return zero when no rows or no non-null values qualify. NULLIF returns NULL instead of dividing by zero. Use it only if that result is intended.

The check covers direct aggregate denominators in flat SELECT lists. It skips CASE, HAVING, analytic calls, grouped COUNT(*), arbitrary column divisors and wrapped expressions. It does not infer actual data values.

## OL028 · Nullable aggregate in NOT IN

Run `python3 core/oralens.py core/aggregate_not_in.sql`. The [example](aggregate_not_in.sql) flags line 2. A scalar NOT IN subquery selecting a single ungrouped MIN, MAX, SUM or AVG can return one NULL even when the input column is declared NOT NULL. Filtering out NULL inputs still permits an empty input. Review whether an empty input should instead produce no rows. The example uses HAVING COUNT(author_id) > 0 to suppress the empty or all-null group.

The rule needs no catalog. It covers direct column arguments on one simple table, optionally with WHERE. It skips COUNT, wrappers, analytic calls, grouping, HAVING, set operations and complex sources. OL002 separately checks nullable bare columns and OL024 checks literal lists.

## OL029 · Duplicate removal across tagged branches

In [tagged_union.sql](tagged_union.sql), OL029 marks UNION at 2:1. Both branches use DISTINCT and have different leading integer tags. Check result types and the plan before considering UNION ALL. Removing either branch DISTINCT can change row counts. The check covers two flat branches with one direct value column and one simple source each. Overlapping tags, binds, additional set operators and arbitrary UNION statements are skipped.

## OL030 · Correlated scalar aggregate

[scalar_review.sql](scalar_review.sql) flags the inner SELECT at 2:9. The aggregate depends on the outer alias. Inspect plan starts and row counts before changing it. The optimizer may transform the query. If testing a grouped join, preserve unmatched rows and check zero versus NULL for COUNT.

This review covers a direct scalar aggregate in the SELECT list with one explicitly aliased table per scope and a single equality connecting the two aliases. It skips unqualified keys, shadowed aliases, multiple sources, grouped subqueries and EXISTS. The independent count in the example is a control with different semantics.

## OL031 · DISTINCT over complete grouping keys

[grouped_distinct.sql](grouped_distinct.sql) marks DISTINCT at 2:8. Projecting each grouping key directly keeps groups distinguishable. Verify output and plan before simplifying. The second SELECT retains only COUNT(*). Different groups can have identical counts, so DISTINCT may be necessary.

Only simple column keys with matching qualifiers in a flat SELECT are checked. Aliases do not substitute for missing columns. Expressions, ROLLUP, CUBE, GROUPING SETS and partial key projections are skipped.

## OL032 · Fixed status in WHEN OTHERS

[handler_status.sql](handler_status.sql) flags WHEN at 2:11. OL032 checks a final WHEN OTHERS handler containing only a fixed RETURN or a simple assignment of an integer, NULL or Boolean constant. A status may be part of the API contract. Verify where the original diagnostic is retained before changing the contract. Multi-statement handlers and calls are skipped. OL015 separately handles NULL-only handlers.

## OL033 · Explicit cursor without a visible CLOSE

[cursor_scope.sql](cursor_scope.sql) flags OPEN at 2:3. OL033 tracks explicitly declared local cursors opened with OPEN and no later visible CLOSE. A local cursor can be closed automatically on scope exit. Review its lifetime, especially before reopening it. This is a lexical check, not proof of a leak. A conditional or exception-only CLOSE can suppress the review. Cursor FOR loops, qualified package cursors, dynamic SQL and REF CURSOR transfers are outside its scope.

## OL034 · Review SELECT INTO exceptions

[select_scope.sql](select_scope.sql) flags SELECT at 2:3. A direct single-column SELECT INTO may return zero or multiple rows. Check NO_DATA_FOUND and TOO_MANY_ROWS, including whether the caller should receive them. Intentional propagation can be correct. The second example explicitly propagates both. Do not add a silent handler to clear a review.

The check accepts handlers in the current or enclosing executable block, including WHEN OTHERS. It does not evaluate handler quality, uniqueness constraints or caller behavior. It skips SELECTs inside exception handlers, aggregates, BULK COLLECT, DUAL, explicit row limits and complex projections. OL020 covers grouped and combined queries.

## OL035 · Repeated SELECT expression

The second and subsequent matching outputs are marked in a simple outer SELECT.
The check compares single-column built-ins and scalar COUNT, MIN, MAX, AVG or
SUM subqueries over a simple table with an optional qualified equality.
Output aliases and case are ignored. Arbitrary functions, set operations and
literal arguments are skipped. A repeated expression does not establish how
many times Oracle evaluates it. Compare execution plans before rewriting.

## Dynamic SQL review

Run `python3 core/oralens.py core/dynamic_review.sql`. OL005 points to 7:37
in the assignment. Direct literals, q quoting, simple variable assignments
and concatenation are supported in straight-line code. A known SELECT, WITH,
INSERT, UPDATE, DELETE or MERGE is reviewed once with the supplied catalog.
Findings point into the defining literal. PL/SQL blocks inside strings are
not recursively analyzed. Runtime expressions, control flow and interrupted
assignment sequences may leave the query unresolved. Bind values are never
substituted. OL021 still checks the outer concatenation independently.

### Partial templates

Desktop can preview unknown simple identifiers in concatenations. CLI and CI
skip checks on incomplete text. [Try the example](dynamic_preview.sql) using
the [Desktop guide](../DESKTOP.md#try-runtime-values). Test substitutions
replace marked positions only. Repeated names use one input. SQL bind
placeholders remain unchanged. No runtime values are inferred.
