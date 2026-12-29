# Changelog

## Unreleased

- Extend conservative metadata-backed nullable NOT IN and numeric IN/BETWEEN checks; isolate direct outer-join filters by SELECT block. Cover multi-argument filtering functions, ordered and LIKE NULL comparisons, and ordinary FORALL DML. Add CLI `--fail-on-findings` and synthetic cross-engine controls.
- Refresh Action and contribution guides. Existing formatter safety limits remain unchanged.
- Review follow-up: retain legacy (+) markers through grouped expressions, keep compound SELECT scopes separate, prove direct nullable-column guards, narrow reversed NVL, extend exact browser numeric bounds/connected components and capture multi-table INSERT targets. Identify CLI CI flag as unreleased.

## 1.3.0

- In single-query browser review, OL009, OL011 and OL012 outside simple SELECT statements appear as additional hints, separate from shared rule counts and exports. Mixed logs and Visual Basic blocks can now receive input-specific guidance.

- Aligned browser source positions for ten shared checks. CI now compares rule codes, multiplicities and source positions for all 25 shared checks. Added a public benchmark exporter and four diagnostic examples with controls.

- Extended PL/SQL diagnostics to nested blocks, routine-local declarations, simple string transfers, %TYPE and named %ROWTYPE fields. Added SELECT INTO hints for reported ORA-01403 and ORA-01422.

- Added PL/SQL literal assignment checks for string length, numeric precision, integer bounds and NOT NULL. SELECT INTO checks local record fields. A single matching local signature can identify the mismatched argument.

- Added branch and column hints for UNION and UNION ALL (ORA-01789, ORA-01790). Desktop can follow named projections through chained CTEs, inline views and JOIN sources. Added 19 catalog and 16 set-query scenarios.

- Extended Desktop conversion hints to flat joins, one direct-projection CTE and conditional expressions. DECODE checks search and return types separately. Added 30 catalog scenarios.

- Desktop uses imported column types for numeric comparisons and TO_NUMBER in supported SELECT queries. Select a hint to highlight the column. These are candidates only. OraLens cannot inspect stored values.

- Added local dynamic SQL hints for empty or misplaced clauses, literal NULL, bind modes, SELECT target counts and missing or unexpected RETURNING clauses. Added 26 synthetic cases.

- Added explicit cursor argument checks and source hints for repeated OPEN (ORA-06511) and use after CLOSE (ORA-01001). Added 20 synthetic cases.
- Compare simple cursor projections against FETCH INTO targets for PLS-00394. Check SELECT and FETCH BULK COLLECT lists with conservative handling of record collections and wildcards.
- Check RETURNING expression counts, direct record field targets and repeated bind names in anonymous blocks containing RETURN.
- Separate dynamic SQL input and output bind diagnostics for BULK COLLECT and simple RETURNING lists. Check browser navigation to both the reported position and the suspected token.
- Add source evidence for missing SELECT/predicate expressions, LIMIT, and dynamic SQL separators and bind counts, including literal OPEN FOR and SELECT INTO.
- Inspect complete operands for conversion hints, exclude privilege lists and separator text, and expand metadata-backed OL010 and reversed OL009 comparisons.
- Review static DML in procedural CASE arms and recognize double-quoted target identifiers without mistaking strings for names. Preserve PL/SQL CASE conditions across statement boundaries and report unfinished CASE constructs more precisely in browser review.
- Explain intentional full-table cleanup without suppressing the advisory; compare OL026 locations across engines, including Unicode and CRLF controls.
- Align ordinary static DML warnings inside PL/SQL across Python and browser; require zero shared-code differences on 1,000 synthetic cases.
- Cover nested queries, CTE chains, scoped aliases, correlated projections, analytic windows and MERGE with positive and negative controls. Validate correlated projection qualifiers when the relevant scopes are complete.
- Rank shared source evidence by error-code relevance, reported line and explicit structural observations.
- Diagnose literal dynamic SQL and USING counts, local call signatures, INSERT/SELECT and VALUES counts, mixed expressions, date formats and exception handling.
- Offer ALL_ERRORS and NLS dictionary checks and suppress source evidence when named frames do not match the editor.
- Explain pasted Oracle and PL/SQL Developer error stacks in Desktop and the browser using a shared offline parser.
- Distinguish root-cause candidates, compiler context, call frames and supplemental messages. Only link named frames to matching qualified source units.
- Show original messages locally and offer bind-based dictionary checks for source and argument metadata.
- Separate offline browser and Desktop JavaScript from the HTML and verify generated bundles in CI.
- Browser checks distinguish NULL assignment from comparison and handle additional zero literals and grouped constant DML filters.
- Compare targeted synthetic regressions across both analysis engines.

## 1.2.0
- OL010 names both resolved columns and their declared type families. Numeric literals are not reproduced.
- The bilingual error index now includes 100 entries with local keyword search and 30 worked examples.
- Verified the extension command in a real VS Code host. The VSIX is distributed through GitHub.
- Online review detects pasted error stacks, marks reported text and links 30 paired examples.
- Added a VS Code extension preview and PyPI quick starts. Desktop rules are unchanged.
- See [architecture review](ARCHITECTURE-REVIEW.md) for boundaries and regression checks.

## 1.1.0 · 2026-12-22

- Online now includes 25 checks, 50 Oracle error explanations, tab comparison, plan review and spreadsheet export.
- Added English and Russian entry points, an ORA-01722 walkthrough and a synthetic SQL lab.
- Desktop retains the 35-rule engine. Online features are separate from the desktop bundles.

## 1.0.0 · 2026-12-19

- Include the 35 checks, plan comparison, dependency explorer and navigation from the release candidate.
- Verify that the default browser completes the first authenticated review before automated Chrome navigation.

- Keep the local server running if the browser launcher reports a failure. Show a manual opening hint.
- Check Definition, Back and normal restart on extracted Windows and macOS builds.

## 1.0.0-rc.1

- Clarify the difference between opening SQL and importing schema definitions.
- Explain nested exception handlers, concatenated SQL with binds and loop inserts in context.
- Add interactive examples for predicate grouping, nullable subqueries and plan estimates.

- Browse identifier references, return to earlier positions and undo the
  last rename per tab. Navigate formal parameters and CTE column lists.

- Extend table and alias completion, highlight selected identifiers and
  navigate declarations. Preview local variable renames in simple blocks.

- Compare measured root time and I/O across plans, adjust the possible
  regression threshold, inspect changed operations and export a standalone
  HTML comparison without SQL or object names.

- Import UTF-8 execution plan files and optional I/O and memory columns.
  Inspect estimate gaps, repeated starts and resource leaders. Follow
  opt-in Performance Advisor links between SQL and table access steps.

- Extend Performance Advisor with repeated source references, correlated
  subqueries, simple LEFT JOIN candidates, unreachable CTEs and expandable
  rewrite options with verification steps.

- Add Desktop Performance Advisor with priority filters, possible N+1
  lookups, repeated SELECT and function candidates, and DML scope checks.

- Trace upstream callers and downstream data access in Dependencies.
  Search the routine summary by name, compare estimated complexity and
  inspect local routines with no other detected name references.

- Link PL/SQL calls to same-document definitions, navigate a bounded call
  tree, and identify possible direct and mutual recursion in Dependencies.

- Trace CASE alternatives, map local procedure parameter modes, and retain
  dynamic SQL across verified calls. Explain unresolved call effects by line.

- Trace nested IF and ELSIF paths, follow SQL concatenation across branches,
  and simulate opaque function results by source location.

- Separate RETURNING INTO targets from USING inputs, map bind positions
  to source locations and preview simple IF/ELSE SQL paths independently.

- Count nested USING expressions, check EXECUTE IMMEDIATE queries and DML,
  and show unmatched bind positions in recovered and simulated SQL.

- Reuse the macOS and Windows test runners to build and verify archives, avoiding a second hosted runner queue.

- Added partial reconstruction, on-demand SQL previews and isolated test values. Simulations compare bind occurrences with simple OPEN FOR USING arguments.

- Added bounded dynamic SQL review for constant EXECUTE IMMEDIATE and OPEN FOR statements. Findings point to original literals. Desktop lists recognized calls and skipped sites.

- OL017 recognizes nested inline cursor queries, static OPEN FOR queries and WITH inside loops.

- Added OL035 for repeated projection functions and simple scalar aggregates, with ten paired regression cases.

- OL009 covers seven additional single-argument functions and more WHERE operators.

- OL015 recognizes silent RETURN and ROLLBACK exits. OL032 detects fixed results after ROLLBACK.

- OL025 follows legacy (+) edges. OL012 covers longer unfiltered comma lists.

- OL010 covers reversed numeric literals and direct text-to-number column comparisons.

- JSON exports use an explicit field list and exclude output lineage.

- SQL complexity breaks down structural scores by SELECT statement.

- Column lineage maps SELECT outputs to catalog columns and identifies unresolved expressions.

- Complete now resolves local SELECT aliases and direct derived columns.

- Bookmarks marks lines separately in each open SQL tab.

- Outline jumps to statements, CTEs and PL/SQL declarations.

- Complete suggests tables and columns from the loaded schema.

- Snippets inserts Oracle examples or personal templates and supports local JSON import and export.

- Find and replace supports literal text and regular expressions in the active tab.

- Extended Format SQL to nested SELECT statements, simple CTE lists and CASE expressions with token verification and a depth limit.

- Added self-contained HTML reports with local filtering and pagination. The export excludes SQL, source file names and free-form diagnostic messages.

- Added a per-tab SQL Health dashboard and a rule filter that works with severity and pagination.

- Added Desktop severity filters, filtered pagination and severity in Desktop JSON exports.

- Added OL034 for [review select into exceptions](core/select_scope.sql) with ten paired regression cases.

- Added OL033 for [explicit cursor without a visible close](core/cursor_scope.sql) with ten paired regression cases.

- Added OL032 for [fixed status in when others](core/handler_status.sql) with ten paired regression cases.

- Added OL031 for [distinct over complete grouping keys](core/grouped_distinct.sql) with ten paired regression cases.

- Added OL030 for [correlated scalar aggregate](core/scalar_review.sql) with ten paired regression cases.

- Added OL029 for [duplicate removal across tagged branches](core/tagged_union.sql) with ten paired regression cases.

- Added automated checks for README examples, rule counts, catalog requirements and local documentation links.

- Added OL028 for [nullable aggregate in not in](core/aggregate_not_in.sql) with ten paired regression cases.

- Added OL027 for [possible zero aggregate divisor](core/aggregate_division.sql) with ten paired regression cases.

- Extended OL026 to true integer comparisons and grouped AND/OR filters. Added ten paired cases covering constant filters and restrictive controls.

- Added OL026 for standalone UPDATE and DELETE without an outer WHERE. See [DML scope](core/dml_scope.sql).

- Added OL025 for disconnected comma-separated sources with simple WHERE filters. Added ten paired cases and a [runnable example](core/disconnected.sql).

- Added bounded OL022 checks for nested AND/OR groups, with a [pair of examples](core/grouped_conflicts.sql).

- Extended OL022 and OL023 to explicit TO_DATE calls with seven numeric date masks and four-digit years.

- Added DATE literal comparisons to OL022 and OL023, including reversed comparisons and BETWEEN. Tested 324 comparison pairs around leap day.

- Extended OL022 to detect disjoint numeric IN lists and conflicts with bounds, exclusions and NULL tests within one AND branch.

- Moved OL004 to the WHERE tree for flat outer joins. Grouped filters, OR alternatives, negation and reversed comparisons now produce at most one finding per affected alias. Added 40 regression cases.

- Added OL022 for conflicting predicates, OL023 for redundant filters and OL024 for scalar NOT IN lists containing NULL. Added 60 synthetic cases and 324 numeric comparison pairs.

- Moved OL001 and OL005 to a boolean expression tree. Mixed AND and OR checks now include JOIN ON, HAVING and PL/SQL IF or ELSIF. Direct NULL comparisons in searched CASE conditions are also reviewed.

- Shared Oracle lexical handling across review, dependencies and formatting. OL006–OL008 and column lineage now use a partial SELECT tree with separate syntax and scope links.

- Added 400 paired synthetic regression cases and enabled OL006–OL008 on fully resolved CTEs and inline views.

- Extended OL001 and OL003–OL005 for CASE conditions, explicit date cutoffs, Oracle (+) joins and PL/SQL IF checks. Added `--encoding cp1251` for the CLI.
- Added worksheet limits, moved Desktop POST authentication to a header and pinned artifact actions by commit.

- Added OL020 for grouped or combined SELECT INTO and OL021 for concatenated EXECUTE IMMEDIATE expressions.

- Fixed OL005 identifier boundaries, missing dependencies after JOIN conditions and misleading previews of interrupted plan tables.
- Added UTF-8 file checks, paginated findings, an expanded XLSX size limit and versioned preview archives. Publishing requires a manual workflow run.

- Added a local DBMS_XPLAN viewer with two synthetic examples, collapsible operation trees, per-start row comparisons and changes in operation counts.

- Added a Desktop dependency map with SQL operations, CTE links, possible calls, search and source navigation.

- Added OL017 for SQL inside loops, OL018 for literal zero divisors in SQL and PL/SQL, and OL019 for unreferenced IN parameters.

- Added PL/SQL checks for unreferenced scalar locals (OL014), silent catch-all handlers (OL015) and explicit commits inside loops (OL016). The Action now includes common PL/SQL file extensions.

- Added five plan-review hints (OL009–OL013) to Core, Desktop and the GitHub Action. Only OL010 needs a schema.

- Added the [OraLens GitHub Action](ACTION.md) for changed SQL files, optional CSV metadata, annotations and strict mode.

## 0.1.0 · 2026-12-15

- Trace direct column aliases through simple CTE chains and inline views in Column sources. See the [example](core/lineage.sql).

- Added OL006–OL008 for direct SELECT columns and table qualifiers in catalog-backed reviews.

- Added a clickable Column sources panel for direct SELECT items when a schema is loaded.
  See the [Desktop example](DESKTOP.md#column-sources).

- Added standalone Windows x64 and macOS arm64 ZIP distributions.

### Review accuracy and performance

- Track simple CTE declarations in OL002 so unrelated tables remain eligible for nullable NOT IN checks.

- Shared masked SQL and indexed line offsets across review checks. See the [benchmark](ARCHITECTURE.md).
- Reduced misleading findings for CTEs, NULL concatenation and unfinished Oracle alternative quotes.
- Restricted Desktop scripts to a fresh per-page nonce and disabled referrer sharing.

### Core

- Added local review for mixed AND/OR conditions, nullable NOT IN subqueries, inclusive date cutoffs, filtered LEFT JOINs and direct NULL comparisons. See the [rules and examples](core/README.md).
- Added CSV and optional XLSX import for Oracle column definitions. OL002 and OL006–OL008 need this catalog. The other four checks run without it.
- Added a formatter for flat SELECT statements with configurable keyword case, indentation, commas and alignment.

### Desktop

- Added a matching header mark and browser icon, plus a visual first-run guide using the built-in examples.
- Added a local browser editor with tabs, light and dark themes, clickable findings and JSON export.
- Added a schema explorer, sample catalog and Oracle export query generator.
- Added line comparisons between tabs and against the original text of a tab.
- Extended formatting from a single query to complete SELECT scripts, the current statement or a selection. The preview can be copied, opened separately or applied in the editor.

### Project

- Added four GitHub issue forms and a pull request checklist.
- Added cross-platform tests for Core and Desktop, including a Python 3.9 run without optional packages.
- Added contributor guidance, security reporting instructions and a [roadmap](ROADMAP.md).

### Known limits

The reviewer is pattern-based. It does not validate SQL syntax or compile PL/SQL. The formatter skips unsupported input instead of applying partial edits. See the [Desktop guide](DESKTOP.md) for scope and size limits.
