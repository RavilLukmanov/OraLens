# OraLens Desktop · First review

## Choose a build

Open GitHub → Releases → v1.3.0. Choose Windows x64 or macOS arm64. Verify the archive using SHA256SUMS.txt and extract the ZIP. Keep the whole OraLens folder together. Launch OraLens.exe on Windows or OraLens from Terminal on Apple silicon. The builds are unsigned. If blocked, use the source instructions below.

## A five-minute tour

1. Start with the built-in editor example. Click OL004 or OL005 to inspect the highlighted location.
2. Choose **Import Data → Load Sample Schema → Open sample NOT IN query**. A new tab opens. Expect OL002 on the first statement only. BOOKS.AUTHOR_ID allows NULL, while AUTHORS.AUTHOR_ID does not.
3. Choose **Open SQL** for your own code. Use **Import Data** only for column definitions. For a reproducible example use core/columns.csv from the source checkout. Leave out table records.
4. Choose **Execution Plans → Load sample plans** and compare estimated and actual rows. A mismatch suggests an investigation. It cannot establish runtime impact by itself.
5. Use **Save copy** for edits in each tab before closing. Stop the server with Ctrl+C.

## Troubleshooting

| Symptom | Next step |
|---|---|
| No browser window | Keep the console running and copy its local URL into a browser on the same machine. |
| Only 30 rules available | Load the sample schema and rerun the review. |
| Missing OL002 | Check the nullable flag on the subquery column and confirm the sample schema is active. |
| XLSX unavailable from source | Export the column definitions to UTF-8 CSV or install openpyxl in the active Python environment. |

## Run from source

From the repository root run `python3 desktop.py` with Python 3.9+.
For XLSX use an environment with openpyxl installed. No packages are needed for CSV.
The default browser opens a local editor. If the browser cannot open, copy the complete local URL into a browser on the same machine. Keep this session URL private. The console prints “Editor connected.” once after the first successful review request. Packaged apps support `--no-browser` for manual opening.
Keep the terminal open. Stop with Ctrl+C. Closing the tab alone does not stop Python.

The sample shows OL004 and OL005. Click a finding to select its location.
Open a UTF-8 SQL file or paste SQL. Press Cmd/Ctrl+Enter after edits.
Try core/not_in.sql with core/columns.csv to enable OL002.
Load trusted metadata only. The combined encoded request limit is 12 MB.
The server binds to loopback and writes metadata to a temporary directory
during import. SQL is reviewed in memory, never executed. Browser extensions
may access page contents. Use synthetic data for testing.
There is no autosave. Copy edits before closing or reloading.

Run tests with `python3 -m unittest test_desktop` and
`python3 -m unittest discover -s core`.

## Review workspace

Open multiple UTF-8 files or create a blank tab with +. A dot marks edits.
Save copy downloads the active buffer without overwriting the source.
Keep a copy before closing. The dot remains because downloads cannot be verified.
Use Wrap or A− / A+ for long lines. Drag the divider or focus it and use
the arrow keys. Catalog selection applies to all tabs and invalidates reports.

The review pane shows the detected object type and keyword counts, not a
parse tree. Rule coverage describes which rules ran, not how much code they
understood. No PL/SQL compilation or dynamic SQL evaluation is performed.
Export JSON includes findings, locations, counts, structural complexity and rule codes.
It omits SQL source, column sources and output lineage. Finding messages may
still contain schema and column names. Review before sharing.

## Execution Plans

Open **Execution Plans** from the toolbar without changing the SQL editor. Choose **Load sample plans** for a synthetic comparison. Click a plan card to select its tree. Click an operation with a triangle to collapse or expand its children. The table scrolls horizontally on narrow screens.

In Plan A the BOOKS access starts 40 times with an estimate of one row per start. Actual rows total 800, or 20 times the expected total of 40. Plan B illustrates a hash join. The two examples are invented for learning and do not measure Oracle performance.

### Paste a plan

Expand **DBMS_XPLAN input**. Clear the samples, paste a plain-text
operation table or choose a UTF-8 file for Plan A. Optionally add Plan B,
then select **Analyze plans**. A file replaces the corresponding field. Keep the header, lines and indentation intact. Each table needs Id and Operation as its first two columns. Paste only the table and optional plan hash. Omit SQL text, predicate details, bind values and other sensitive content. The local server receives the pasted text. Closing the dialog retains inputs until cleared or the page is reloaded. Plan data is excluded from the SQL review JSON.

### Interpret the report

- Rows or E-Rows is the optimizer estimate. A-Rows and Starts are optional. A / expected divides actual rows by estimated rows times starts. Missing values and zero denominators produce a dash. Zero actual rows with positive expected rows give 0×. Highlights at or above 10× or at or below 0.1× are review prompts.
- Counts using K, M, G, T or P are approximate decimal multiples. Partial fetches, parallel execution and rounded data can distort comparisons. Check the execution context and ensure equivalent inputs.
- Full scans and join methods are descriptive. A full scan can be appropriate. Root buffers, actual elapsed time and optimizer cost are displayed separately when supplied. Child timings and buffers are not added together.
- The A → B comparison counts operation and object pairs, excluding inactive rows marked with a minus. Plan step IDs are local to each plan. Matching counts do not guarantee identical predicates, order or hierarchy. No faster plan is declared.
- One plan per field, up to 1,000 operations and one million characters. No XML, HTML, screenshots, wrapped rows or multi-plan reports. Lost indentation can force a flat list. The parser does not resolve adaptive branches beyond explicit inactive markers.

### Compare measured performance

Load two plans and choose **Analyze plans**. Plan A is the baseline. The
root table compares observed A-Time in seconds, Buffers, Reads, Writes,
A-Rows and Starts. Differences are B minus A. Percentages use A as the
denominator. Missing values and percentages with a zero baseline show a
dash. No missing counter is inferred from Cost or estimated Time.

A possible regression is flagged when root A-Time increases by at least
the selected percentage (10% by default). This requires step 0, positive
baseline time and matching reported root Starts and A-Rows. Otherwise the
verdict is inconclusive. Equal totals do not establish equal work. Verify
binds, data, fetch depth, caching, parallelism and repeated measurements.

Switch plan cards to see Added, Removed and Changed operations. Labels
show A → B values even while viewing B. Matching uses the operation and
object name, independent of step numbers. Repeated pairs show Ambiguous
or Count changed. A different parent label is detected only in trees
with indentation. Predicates, sibling order and aliases are not compared.

**Export comparison HTML** saves a standalone report locally with the
selected threshold, decision, root metrics and marked operations. It omits
SQL, object names, plan hashes, raw operation strings and predicates.
Review the remaining numbers and step IDs before sharing.

### Investigate execution statistics

- **Row estimate gaps** lists large mismatches and positive output with a
  zero estimate. Compare total expected rows with total actual rows and
  check actual rows per start. A zero denominator has no ratio.
- **Repeated starts** sorts operations with more than one start. Compare
  starts per parent start, actual rows per start and buffers per start.
  Missing parent counters stay blank. A high count alone can be normal.
- **Resource leaders** ranks the top five positive values separately for
  Buffers, Reads, Writes and A-Time. Root, inactive and zero-start rows
  are excluded. Parent and child measurements can overlap. Select a step
  to expand the tree and locate it. Used-Mem and Used-Tmp are shown when
  supplied. Estimated Time and Cost do not stand in for observed A-Time.

### Connect a plan to SQL

Open a single SELECT, WITH query, UPDATE or DELETE in the editor. In the
plan dialog enable **Compare with Performance Advisor** and analyze plans
for that same statement. Only enable this for plans you can associate with
the editor text. Each plan is matched independently. Sample loading leaves
matching off. Editing the SQL clears the linked results.

**Advisor matches** offers source and operation links based on table names,
including simple correlated subqueries. The scanner skips ambiguous schema
matches, inactive or zero-start rows and index-only operations. It cannot
verify cursor identity, predicate equivalence or causality. Compare the
actual predicates before acting on a candidate link.

## Performance Advisor

Select **Performance** to inspect the active document locally. Use **Open
example** to try four patterns in a separate tab. Filter by priority, select
a source position, or choose **First occurrence** to compare a repeated
expression. Editing the SQL clears the results.

- **P1** prioritizes unrestricted changes, Cartesian joins and possible N+1
  lookups. N1 replaces OL017 in this panel when a loop query has a WHERE
  reference matching an active FOR variable. Name collisions are possible.
- **P2** includes other SQL and commits inside loops, repeated SELECTs,
  repeated call syntax, correlated aggregates and selected function-wrapped
  DML filters. Compare actual starts, inputs and transaction boundaries.
- **P3** includes single-sided DML ranges and other plan review prompts.
  A range can be selective. Check row counts and the access path.

REPEAT compares static SELECT tokens, including literals, INTO targets
and hints, within a scanned block. CALL compares qualified or locally
declared function syntax in one SQL statement, assignment or return
expression. It can include collection access. The first repeat links
back to the original. Different variable values, writes and function
side effects can make repetitions necessary.

The first 200 suggestions appear in priority and source order. The
advisor does not execute SQL, inspect runtime plans or change CI results.
Standard Review and exports keep their existing rule set.

### Rewrite review

Choose **Performance → Rewrite example** and expand **Rewrite options and checks**.
The example is for static review only. Its final statement deliberately
contains an unused CTE. No text is replaced or executed.

| Hint | What to check |
| --- | --- |
| SOURCE | Compare the first two references to a source within one statement. They may serve different roles. Repeated names do not prove repeated physical scans. |
| CORRELATED | A nested SELECT uses an outer alias. Check plan starts and row counts. Existing OL030 scalar aggregate findings carry the same advice without a duplicate. |
| LEFT_ONLY | A simple LEFT equijoin contributes no projected columns. Verify uniqueness of the right key before testing removal. |
| UNUSED_CTE | No dependency path connects this top-level CTE to the main query. Inspect the entire unreachable chain. |

In the first example, both EXISTS clauses read BOOKS using the same author
key. The second requires an active book, so any matching row also satisfies
the first. For this example, compare the original with this shorter form.

```sql
select a.id from authors a
where exists (
    select 1 from books c
    where c.author_id = a.id and c.active = 1
);
```

Compare result multiplicities and actual work on representative data. The
same simplification is unsafe when two different rows can satisfy unrelated
conditions. The advisor does not infer schema constraints or estimate savings.
It skips unsupported scopes such as nested WITH, complex inline sources for
CTE reachability, and set operations combined with WITH.

## Dependencies

Select **Dependencies** beside Review. The active tab is analyzed locally on demand, even without a schema. **Open example** adds a new tab containing a synthetic package. The original editor stays intact.

1. Expect eight references. The initial map centers on DEMO.REPORTING.REFRESH_TITLES.
2. Select ATTRIBUTED to see its two inputs and one consumer. Select BOOKS to see its source DEMO.BOOKS. The line and column after CTE identify the declaration.
3. Choose **Show all references**. Select CALL, search for audit_log and click the remaining reference to jump to line 17.
4. Switch to Review to see findings. Editing source clears the map. Select Dependencies again to rebuild it.

### PL/SQL call tree

Choose **Call example** for two routines that call each other. In the
example each call decreases a counter, so a cycle alone does not establish
infinite recursion. Choose a root in the dropdown. Cycle members are listed
first and share a group number. Expand a routine and click **Call** or
**Definition** to select the corresponding source location.

The tree covers the active document, independently of reference filters.
It stops at a repeated path, 12 levels or 300 displayed calls. Choose a
different root to explore deeper. External or ambiguous calls remain
unverified. Dynamic SQL, synonyms and runtime dispatch are outside the
analysis. If the scan exceeds 2,000 references or definitions, the tree
does not report cycles.

### Reviewing a change

Choose **Dependencies → PL/SQL call tree**, then select a routine.
The following views use the active document, independently of map filters.

- **Change impact** follows calls in reverse. Each caller appears once at
  the shortest distance. Direct callers are one hop away. Script calls
  appear separately. Select a line to inspect how a caller reaches the
  next routine. External reports and other files are outside this view.
- **Data access** follows outgoing calls. Counts are distinct table or
  view names per direction. A name can be both read and written. The
  list keeps each source reference, excludes CTE aliases and labels
  indirect access with the owning routine. Writes mean INSERT, UPDATE,
  DELETE or MERGE. Reads mean explicit SELECT sources. Triggers and
  implicit reads are not inferred.
- **Routine summary** sorts routines by estimated cyclomatic complexity
  (CC). Search by name and select an entry to make it the root. R/W
  counts direct read and write references, including repeated uses.
- **Possibly unused** marks local definitions without another detected
  use of their name. Check ambiguous references and generated SQL before
  removing code. A missing hint does not prove that the routine runs.

CC starts at one per routine and adds one for each IF, ELSIF, LOOP and
WHEN, excluding closing keywords. FOR and WHILE count once via LOOP.
WHEN includes CASE arms, handlers and SQL clauses. Boolean operators
are not counted separately. Nested routine decisions belong to that
routine alone. Use this estimate to prioritize review.

Try **Call example** and select DEMO_WALK.VISIT_NODE. Its Data access
list includes the update of DEMO_STEPS through VISIT_CHILD.

### Reference map

Inputs flow toward the selected node. Outputs flow away from it. Calls are shown separately. Search and operation filters apply to the map and list. The map shows up to 12 neighbors per group. The list shows 40 references per page and reports truncation after 2,000 references.

This is a static overview of common FROM, JOIN, INSERT INTO, multi-table INSERT ALL/FIRST targets, UPDATE, DELETE and MERGE patterns. A table and a view cannot be distinguished from their names alone. Calls are candidates based on syntax, including qualified calls and locally declared routines. OraLens cannot verify the callee or resolve overloads, synonyms, database links, quoted object names or dynamic SQL. Complex statements may produce missing or incorrect links. The map does not add names to Export JSON.

## PL/SQL on main

Choose **Open SQL**, open [plsql_review.sql](core/plsql_review.sql), then click **Analyze SQL**. The report should show three findings in an anonymous block. Click OL016 to jump to the commit on line 7. A schema is optional. All three checks also run in the CLI and GitHub Action.

Open [plsql_loop.sql](core/plsql_loop.sql) to review a procedure. Expect OL019, OL017 and OL018 in line order. Click OL018 to locate the division on line 9. The example contains intentional issues and needs no database connection.

## Performance checks on main

Choose **Import Data → Load Sample Schema**. Close the dialog, open [performance.sql](core/performance.sql), then select **Analyze SQL**. Expect 35 active rules and five Review cards, OL009 through OL013. Remove the schema and analyze again. Expect 30 active rules and four cards. OL010 requires a known column type. The original 0.1.0 release predates these checks.

With the sample schema, analyze [oracle_review.sql](core/oracle_review.sql).
OL010 checks text versus numeric literals in either order and direct
column comparisons in a single-table WHERE or a two-table JOIN ON.
The message includes the resolved owner, table, column and type on both sides when known. A numeric literal is labelled without printing its value. This is a risk of ORA-01722, not proof of a failing row. Actual values are never read.

OL025 counts a direct legacy (+) join as an edge. In the three-table
example, adding the missing condition removes the finding. OL012 reports
one unfiltered comma list even when it contains more than two sources.

OL015 also flags a bare RETURN or ROLLBACK in a final WHEN OTHERS handler.
A plain ROLLBACK before a fixed status triggers OL032. Verify the transaction
and caller contract before changing a handler. With the sample schema, the
full oracle_review.sql example should yield OL010 twice, OL025, OL012 and OL015.

Open [plan_review.sql](core/plan_review.sql). OL009 highlights TRIM on a
filtered column. Applying TRIM to a bind variable is outside this check.
Review the actual execution plan and any function-based index before editing SQL.

OL035 points to repeated projection expressions in the same example. Compare the highlighted output with the earlier expression.

OL017 marks the inner cursor query in plan_review.sql. The outer cursor header is outside its own loop.

## Dynamic SQL

Open [dynamic_review.sql](core/dynamic_review.sql) and choose Analyze SQL.
Expand Dynamic SQL. Two of three calls should be reviewed. Click OL005 to
jump to line 7, column 37 in the assignment. Click the unresolved call to
locate line 12. A runtime function supplies that query, so its SQL is unknown.

Reviewed means static checks ran. Unresolved covers unknown operands and
reconstruction limits. Unsupported covers other statement types. The panel
lists up to 100 recognized calls. The findings list can include additional sites.
Reconstructed SQL is not included in the exported report. Review messages
for identifiers before sharing.

Select Preview SQL under a recognized call to see its text locally.
Partial templates highlight unknown simple operands. Bind placeholders
inside SQL remain unchanged. Closing the dialog clears its preview.

### Try runtime values

Open [dynamic_preview.sql](core/dynamic_preview.sql), choose Analyze SQL and
expand Dynamic SQL. Select Preview SQL on the Partial call. Both highlighted
CATEGORY_ID markers share one input. Enter 42 and choose Review test values.
The preview keeps :minimum and shows one bind position and one USING argument.
Change 42 to NULL and review again to see OL005 in the simulation.

Use synthetic data only. Values are inserted as raw text without escaping
or added quotes. For example, enter an unquoted date when the concatenation
already includes its quotes. Only the local analyzer receives these values.
No query is executed. Editing a value clears prior results. Closing the dialog
clears the inputs. Simulated findings refer to the preview and stay out of the
main review and exports. Both recovered SQL and simulations compare bind positions with USING
arguments for OPEN FOR queries and EXECUTE IMMEDIATE queries or DML.
Nested function calls count as one argument. Repeated names count separately.
Expand Position map to see the original line and column of each argument.
The first 100 rows are shown per group. Totals cover all positions. Missing
or extra slots expand automatically. A missing argument can shift later
matches. The analyzer cannot verify intent, order or types.

For dynamic INSERT, UPDATE and DELETE, the preview compares output binds
after RETURNING INTO separately from USING inputs. BULK COLLECT INTO targets
are counted as well. Anonymous PL/SQL blocks are excluded.

For IF / ELSIF / ELSE, open each labeled path separately. Nested conditions
show labels such as IF / ELSE. OraLens tracks consecutive assignments,
including a shared prefix and a suffix appended after END IF. It does not
evaluate conditions. Joining paths requires an explicit ELSE. Review is
bounded to eight levels and 16 alternatives. An intervening procedure
can change the SQL variable, so it clears the recovered text.

CASE statements and single CASE expressions show one path per WHEN plus
ELSE. This includes a CASE expression inside a concatenation. For example,
the following preview has two alternatives. Only the first has a bind.

```sql
declare
  s varchar2(500);
  c sys_refcursor;
  filtered boolean := true;
  book_id number := 1;
begin
  s := 'select title from books' ||
       case when filtered then ' where id=:id' else ' order by title' end;
  open c for s using book_id;
end;
```

For a simple procedure call immediately before a dynamic statement, the
panel shows the call line and parameter modes in argument order when
verified. Unspecified modes default to IN. OUT and IN OUT invalidate the
corresponding variables, including aliases. A call whose effects cannot
be verified clears the recovered SQL. The analyzer never calls a procedure
or retrieves its definition from a database.

A marker such as @CALL_L4_C12 represents one function result in a
concatenation at line 4, column 12. Supply synthetic output for the whole
call, including any nested expressions. No functions are invoked.
Standalone calls remain unresolved.

## Column sources

Load the sample schema, paste this query, click Analyze SQL and expand Column sources in Review.

```sql
SELECT b.title, a.name, author_id
FROM demo.books b
JOIN demo.authors a ON a.author_id = b.author_id;
```

Click a row to jump to the reference. TITLE resolves to DEMO.BOOKS and NAME to DEMO.AUTHORS.
AUTHOR_ID is ambiguous because both tables contain it. Qualify it as b.author_id and analyze again.

This view maps direct SELECT items against the loaded snapshot. It supports simple joins,
nested SELECTs, set branches and qualified outer references in simple scalar subqueries.
Open core/lineage.sql with the sample schema. All three references trace to DEMO.BOOKS.TITLE.
Simple top-level CTE chains, explicit CTE column lists and inline views preserve direct aliases.
If any output is computed, duplicated or unknown, the entire derived mapping is skipped.
Set operations and nested WITH declarations are excluded from this tracing pass.
OL006–OL008 also check fully resolved CTEs and inline views. Expressions,
wildcards and quoted names are outside this first version. A partial catalog can affect
the mapping. The separate [validation example](core/column_validation.sql) produces OL006, OL007 and OL008 with the sample schema. Column source rows are informational and excluded from Export JSON.
The panel displays up to 500 references.

## Import Data

Open SQL loads source code. Import Data loads column definitions for all
editor tabs. Never select a table dump or a workbook containing private
records. The app reads the first worksheet and sends the selected file
to the local Python process. Select only trusted files.

1. Choose Load Sample Schema and open the sample NOT IN query. Expect OL002.
2. In Schema Explorer, search for AUTHOR_ID to compare its nullability.
3. Choose Remove Schema to clear the active catalog and invalidate old reports.
4. For your own schema choose Generate Oracle Export SQL. Enter an ordinary
   unquoted ASCII owner name. Copy or download the query and run it in Oracle.
5. Export the result with headers as UTF-8 CSV or XLSX. Use Import CSV / Excel
   to load it. Invalid imports leave the previous schema active. The current
   import limit is 8.9 MB. Re-run Analyze SQL after a schema change.

## Compare SQL

Choose Compare SQL to inspect two open tabs, including unsaved edits.
With one tab, or after editing, Before defaults to As opened. This snapshot
is captured when the tab opens and stays unchanged after Save copy.
For a new blank query the snapshot is empty. Closing a tab discards it.

Use Previous, Next or the change selector to review blocks with up to three
lines of context. Click a line from a live tab to jump there. The original
snapshot is read-only. Swap sides reverses the direction of comparison.

Comparison is textual. Spaces, comments, case and trailing newlines count.
CRLF and CR are normalized to LF. Paired lines in a replacement count as
modified. Extra lines count as added or removed. No SQL is executed or saved.
The local endpoint accepts up to 20,000 lines per side and a combined 12 MB
JSON request. Highly repetitive inputs may require smaller selections.

## Find and replace

Press Cmd/Ctrl+F, enter text and press Enter or Shift+Enter to navigate.
Replace edits the current match. Replace all in new tab keeps the original.
Replacement text is literal, including $1. Search includes comments and strings.
JavaScript regex runs in a worker with a 1.2 second timeout. Empty matches
are rejected. Search and output are limited to 250,000 UTF-16 units.

## Snippets

Choose an example, edit its SQL, then insert at the cursor, replace a selection
or open a new tab. Save as new creates a separate copy. Switching templates
discards unsaved edits. Export before reloading the browser. The JSON file
contains personal SQL in plain text. Keep it private.
Import accepts a JSON array of objects with name and sql strings, up to 4 MB,
50 personal templates total, 60 characters per name and 10,000 per body.
A duplicate name or invalid entry rejects the whole import.

## Column lineage

Load a schema and choose Analyze SQL → Column lineage. Each supported SELECT
block contributes its outputs, including nested queries. Click to locate a field.
Direct columns, arithmetic on columns and simple UPPER, LOWER and TRIM inputs
are supported. Use AS to name expressions. Other expressions and wildcards
may appear as unresolved. Results are limited to 500 fields.

## SQL complexity

Choose Analyze SQL → SQL complexity. Click a row to jump to the first SELECT.
Each SELECT, explicit JOIN, simple top-level CTE and recognized logical AND/OR
in WHERE, ON or HAVING adds one point. Add two points per maximum nested
SELECT level below the outer query. BETWEEN separators do not count.
The first 100 supported semicolon-delimited statements are shown. Unbalanced
statements are skipped. This heuristic does not estimate runtime or Oracle cost.

## Complete

Load the sample schema, type DEMO.BOOKS.TI and press Ctrl+Space or Complete.
Enter accepts the first filtered item. Arrow keys navigate. Suggestions use
uppercase unquoted catalog identifiers and explicit table names. For aliases, type SELECT b.ti FROM demo.books b
and invoke Complete immediately after ti. The local analyzer uses the nearest
supported FROM or JOIN binding, including direct CTE and inline view outputs.
Incomplete parentheses and complex projections may prevent suggestions. A bare prefix searches across the catalog.

After FROM, JOIN, UPDATE or INTO, type a table or view prefix such as
BOO to find DEMO.BOOKS without typing the owner. Relation contexts omit
column suggestions. Spaces around the alias dot are accepted. Completion
replaces the rest of the identifier when the caret is inside it.

## Definitions and local rename

Select an entire unquoted identifier to highlight up to 2,000 matching
tokens in browsers with CSS Custom Highlight support. Comments, strings,
quoted identifiers and bind names are skipped. This is a spelling match
across the document, including names in different scopes.

Place the caret on a name and choose **Definition**. A single supported
declaration opens directly. For multiple candidates choose a source line.
The lexical lookup covers simple variables, routines and name AS (...) CTEs.
It does not resolve database objects or overloads.

Choose **Rename** in a flat anonymous block such as this example.

```sql
declare
  v_count number := 1;
begin
  v_count := v_count + 1;
end;
```

With the caret on v_count, enter v_total and choose **Preview changes**.
Review the affected lines before **Apply changes**. Only the editor buffer
changes. Use Save copy to persist it. The initial implementation accepts
new v_ names up to 30 ASCII characters and simple scalar assignments.
Nested scopes, SQL, procedure calls, quoted identifiers and collisions are
rejected. Cancel leaves the text unchanged.

### References and navigation

Choose **References** for a searchable list of matching tokens with line
and column numbers. The list includes declarations and same-spelling names
in other scopes. Narrow the first 2,000 matches with the filter. Select a
result to jump there. **Back** restores the last selection before a
References or Definition jump. Each tab keeps 50 positions until edited.

Definition also recognizes simple CTE column lists and routine parameters
with IN, OUT and IN OUT modes. An omitted mode displays as IN.

**Undo rename** restores the buffer before the most recent applied rename
in the current tab. Switching tabs preserves it. A further edit invalidates
it to avoid overwriting newer work.

## Outline

Choose Outline and filter by name, statement keyword or line number.
The list indexes SELECT and DML keywords, FUNCTION and PROCEDURE names,
and simple name AS (...) CTEs. It skips comments and quoted literals.
This lexical index can include keywords such as FOR UPDATE and omits CTEs
with explicit column lists. Arrows indicate parenthesis depth.

## Bookmarks

Place the caret on a line and choose Bookmarks then Add bookmark.
A dot appears by the line number. Use the same menu to remove it or jump.
Ctrl/Cmd+F2 toggles a mark. F2 and Shift+F2 cycle forward and backward.
Marks last until the tab closes. Unchanged trailing lines shift with edits.
Within a replaced block marks stay by relative line number where possible.
Repeated identical lines can make this mapping ambiguous.

## Format SQL

Open Example.sql and choose Format SQL. Both statements should appear in the
preview, with the original comment between them. The default scope is the
whole file unless you selected text. Format Current Statement uses the cursor.
Between statements it prefers the next one, except immediately after a
semicolon. Format Selection requires one or more complete SELECT queries.

Apply replaces only the previewed range in the active buffer. It invalidates
the old review and never writes to the original file. Open in new tab and
Copy SQL use just the preview. Reset settings restores lowercase, indent 2,
trailing commas and alignment without changing the scope.

Try [format_nested.sql](core/format_nested.sql) to preview a named CTE, a CASE expression and an EXISTS subquery. The formatter supports simple WITH name AS (...) lists, parenthesized SELECTs and nested CASE expressions up to 12 levels. Review the preview before applying.

Each statement must be a supported SELECT. Separate queries with
semicolons. Strings and comments may contain semicolons. Comments between
queries are preserved. Inline comments, hints, set operations, explicit CTE column lists,
Oracle alternative quotes and PL/SQL are unsupported. Lexical errors or
alternative quotes anywhere in the tab can block range detection. No partial
edits are applied on failure. Token verification is not syntax validation.
Maximum input size is 250,000 characters per tab.


## File handling and large reviews

Open SQL accepts UTF-8 with or without a BOM. Convert legacy files to UTF-8 first. Invalid UTF-8 and NUL bytes are rejected. Save copy preserves the original bytes for untouched files. Edited files retain the BOM setting and use the first detected line ending. Reviews display up to 100 findings per page. Export JSON includes every page.

XLSX import rejects archives declaring more than 64 MiB of expanded content across entries. This limit does not bound total memory use.

The first worksheet can contain up to 200,001 rows including the header, 128 columns and 2,000,000 cells. Export a smaller range as CSV if a formatted sheet exceeds these limits.

Open the full launch link from the terminal. The editor clears the fragment and keeps the key in tab session storage for reloads. If storage is blocked, reopen the terminal link after a reload.

## Review conflicting conditions

Use **Open SQL** to load [constraints.sql](core/constraints.sql) and click **Analyze SQL**. No schema is needed. Click OL022, OL023 and OL024 to inspect lines 3, 7 and 11. Change the first upper bound to 150, remove the weaker second filter and remove NULL from the last list. Analyze again to clear all three findings.

Open [grouped_conflicts.sql](core/grouped_conflicts.sql) and click **Analyze SQL**. Expect one OL022 at line 4, column 3. The second query allows book 1. Change the first query's `book_id = 3` to `book_id = 1` and analyze again to clear the warning.

## Check for missing joins

Open [disconnected.sql](core/disconnected.sql) and choose **Analyze SQL**. Click **OL025 · Disconnected FROM sources** to go to line 3, column 20. Compare the two WHERE clauses. Add `AND b.author_id = a.author_id` before the first semicolon and analyze again. Both statements should now be quiet with or without the sample schema.

## Check data changes

Open [dml_scope.sql](core/dml_scope.sql) in OraLens only. Choose **Analyze SQL**. OL026 highlights the unrestricted UPDATE and DELETE on lines 2 and 3. Lines 10 and 11 also trigger OL026 because their filters always hold. Compare them with lines 14 and 15, which still restrict the target. Never run this sample against a database.

## Review aggregate divisors

Open [aggregate_division.sql](core/aggregate_division.sql) and select **Analyze SQL**. Expect OL027 on line 2. Compare the NULLIF guard on line 3. No sample schema is required.

## Review NOT IN aggregates

Open [aggregate_not_in.sql](core/aggregate_not_in.sql). Select **Analyze SQL**. Expect OL028 at 2:52 even without a schema. The HAVING clause on line 3 suppresses the aggregate row when no non-null author IDs qualify.

## Compare tagged UNION branches

Open [tagged_union.sql](core/tagged_union.sql) and analyze it. OL029 marks line 2. Change the second numeric tag to 1 in the first query. The two inputs can now overlap, so the review disappears.

## Inspect scalar aggregates

Analyze [scalar_review.sql](core/scalar_review.sql). OL030 at line 2 points to the per-author count. Compare the independent total below. Use the plan viewer to inspect actual starts when available.

## Compare DISTINCT and GROUP BY

Analyze [grouped_distinct.sql](core/grouped_distinct.sql). OL031 highlights DISTINCT at 2:8. Removing author_id from the projection leaves only counts, which can coincide across authors. The second statement demonstrates this case.

## Review exception status codes

Open [handler_status.sql](core/handler_status.sql). OL032 points to WHEN on line 2. Compare the second block, which propagates the exception. Check the caller contract before changing error handling.

## Check cursor lifetime

Open [cursor_scope.sql](core/cursor_scope.sql). OL033 marks OPEN on line 2. Compare the explicit CLOSE in the second block. Check both the normal and exception paths manually.

## Review SELECT INTO outcomes

Open [select_scope.sql](core/select_scope.sql). OL034 highlights SELECT on line 2. Compare the second block, which explicitly propagates both cardinality exceptions. Review caller expectations before changing the code.

## Filter review findings

After **Analyze SQL**, select **Warnings** for possible correctness or data risks, **Review** for context-dependent checks, or **All** to reset. Each count covers the whole tab. Filters restart pagination and keep the original line and column. Rerunning analysis resets the filter. Export JSON includes every finding with a severity field, regardless of filter. These levels do not change GitHub Action strict mode.

## SQL Health

The dashboard counts warnings, review items and distinct rules matched across the active tab. The bar shows the distribution of findings. It is not a quality score. Select a severity and a rule to narrow the list. Rules are ordered by match count. The visible count changes with the filters. The totals above remain unchanged. Choose **All** and **All rules** to clear both filters. Zero findings does not validate SQL.

## Export an offline report

Choose **HTML** next to **Export JSON** in Review after running analysis. Open `oralens-report.html` in a browser with JavaScript enabled. The report works without OraLens, an internet connection or an Oracle client. It always includes every page and starts with its own filters. Editing SQL disables both exports until analysis runs again.

The HTML contains a UTC generation time, rule names, codes, levels, counts and original line and column numbers. It excludes SQL, source file names, schema contents and diagnostic messages. JSON retains full messages that may name database objects. Inspect either file before sharing.


## Explain Oracle errors

Choose **Oracle Errors**, paste one error stack from Oracle or PL/SQL Developer, and select **Explain errors**. OraLens separates possible causes from compiler context and call frames. Original messages and any invalid input values stay inside the local dialog. They are never sent to the local review endpoint.

Load the matching source before using a reported line. Named stack frames require an explicitly matching qualified object name, and a frame with no verified object is not linked automatically. Positions remain based on the submitted source and can differ from Oracle's compiled source. The read-only dictionary queries are templates with bind placeholders. Supply the correct owner, object and type and verify your privileges before using them in Oracle. OraLens does not run them.


The source evidence section ranks candidate explanations by the error code and
reported position. Explicit counts and calendar checks are distinguished from
heuristics. It recognizes constant dynamic SQL, including alternative quoting
and literal concatenation, common date formats, local routine signatures with
named and default parameters, INSERT and SELECT INTO counts, mixed expression
types, and exception handling patterns. A matching code or line does not prove
a root cause. Runtime-generated SQL, complex overload resolution, wildcard
projections and types that require database metadata cannot be fully resolved
offline. For stored objects, the ALL_ERRORS template helps retrieve compiler
messages in sequence. For anonymous blocks, use the actual submitted text and
error stack.
