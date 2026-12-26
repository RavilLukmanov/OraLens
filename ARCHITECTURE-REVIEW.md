# OraLens engine review

Reproduce the checks from the repository root with Python 3.9+ and Node 22.
Run `python3 -m unittest discover -s core`, `python3 -m unittest test_desktop` and `python3 tools/compare_engines.py`.
The last command compares finding codes and multiplicities for 25 shared rules across 1,000 synthetic inputs.
The test requires zero differences in finding codes and multiplicities for those inputs. Both engines now flag ordinary static DELETE and UPDATE at procedural statement boundaries.
The test also compares one-based line and Unicode code-point column for all 25 shared rules. Explanations, schema checks and general SQL equivalence are outside its scope.

For OL009, OL011 and OL012 the shared totals apply to simple SELECT statements. In the single-query browser view, token matches outside that scope are still visible under Additional browser hints. Batch summaries and JSON exclude those additional matches. This distinction keeps the parity measurement explicit. Unparseable inputs do not count as clean results.

## Offline bundles

The [shared error parser and catalog](web/error-diagnostics.js) are bundled into both editors. Run `node tools/test_error_diagnostics.cjs` to validate log formats, roles and source mapping. Logs stay in the local UI. Named frames require an explicitly matching qualified source. Anonymous frames and uncertain source offsets cannot be linked automatically.

The [shared diagnostic evidence module](web/diagnostic-evidence.js) uses the offline tokenizer and bounded token ranges to inspect common source patterns. Run `node tools/test_diagnostic_evidence.cjs` for synthetic positive and negative controls. Ranked evidence remains heuristic when types, scopes or runtime SQL are unavailable. The 183 schema-free synthetic diagnostic cases include incomplete SELECT/predicates, non-Oracle LIMIT, full comparison operands, privilege-list controls, numeric text, and literal OPEN FOR / EXECUTE IMMEDIATE INTO bind counts. For literal dynamic SQL, input bind counts exclude SELECT BULK COLLECT INTO targets. Static and literal dynamic DML compare RETURNING expressions with INTO targets. A single unqualified record variable is ambiguous and skips the width check. Dynamic output placeholders are checked separately against outer variables, including direct record fields. A procedural RETURN inside an anonymous block does not interrupt input bind counting. Complex targets, multiple SQL statements and WITH subprograms skip bind counting. FETCH width checks require one BEGIN, a unique explicit cursor with a direct SELECT and a known projection. Wildcards, a possible record target and complex collection access skip this check. BULK COLLECT counts target collections independently of LIMIT. For explicit cursors, OPEN checks required and defaulted parameters, argument names, duplicates and ordering. Straight-line tracking flags repeated OPEN and FETCH or CLOSE after CLOSE. Control flow and unrecognized statements discard state. For literal dynamic SQL, the analyzer checks USING arguments, clause order and matching RETURNING clauses. SELECT width checks skip wildcards and possible single record targets. SQL assembled from unknown variables requires manual review. Desktop also tests 73 metadata cases against both ORA-01722 and ORA-06502. Desktop resolves aliases in flat joins, comma-separated sources and chains of up to 32 nonrecursive CTEs and aliased inline views (projection depth up to eight). Named projections can use direct columns, supported built-ins and CAST. Source hints apply to outer predicates only. It checks numeric comparisons, TO_NUMBER, NVL, NVL2, COALESCE, CASE results and separate DECODE search and result lists. A type difference is a review candidate only. Ambiguous names, correlated subqueries, unknown functions and missing tables retain generic analysis. The 16 UNION cases cover top-level UNION and UNION ALL counts and positional type groups. Wildcards skip comparison. Unknown types and NULL do not establish a type group. The browser does not import a catalog. The original 35 PL/SQL assignment cases cover literal initializers, direct assignments, SELECT INTO and local RECORD fields. Numeric precision uses decimal digit rounding. String checks use character counts as a lower bound for byte limits. Another 25 cases exercise nested blocks, routine-local declarations, simple string length propagation and type anchors. Catalog %ROWTYPE resolves named fields only. Missing sizes and unknown encodings are not inferred. Ten exact-fetch controls cover ORA-01403 and ORA-01422. These hints require a matching error and skip bulk fetches and simple ungrouped aggregates. Anonymous ORA-06512 frames do not establish a source line match. No SQL is executed.

The browser source is split into [rule engine](web/review-engine.js),
[additional analysis and messages](web/review-features.js) and
[UI](web/review-ui.js). [Desktop JavaScript](web/desktop.js) is maintained separately
from its HTML. The packaged HTML remains standalone and contains no external
script dependency. Run `python3 tools/bundle_web.py` after source edits.
CI verifies reproducibility with `python3 tools/bundle_web.py --check` and
checks 154 targeted SQL cases (77 queries, each also preceded by a comment)
with `python3 tools/check_web_regressions.py`.

Next, divide desktop JavaScript into transport, rendering and local state
modules with tests for their interfaces. The extracted desktop file still
contains these responsibilities together.
The diagram below is a dependency inventory, not a coverage claim.

| Path | Risk | Regression check |
| --- | --- | --- |
| tools/review_ci.py → analyze → analyze_source → dynamic_sql.review_sites | A change to nested SQL offsets affects CLI and Desktop findings | core/test_lineage.py and test_desktop.py |
| column_sources → resolve_tree → parse_statement | Alias changes can change metadata-based findings | Compare nullable and mandatory subquery projections |
| oralens.catalog_references ↔ aliases.column_sources | The late import in oralens avoids a module initialization cycle | Move common reference parsing into a separate module before changing imports |
| docs/review.html → readErrors → diagnosis cards | Separate JavaScript rules can diverge from Python. Stack frames can refer to another object | tools/check_web_review.py checks position, first cause and unchanged SQL |
| VS Code → isolated Python → analyze | Missing package, stale diagnostics or Unicode column drift | tools/test_vscode.cjs checks the installed package and UTF-16 offsets |

The VS Code preview is limited to schema-free analysis. Review on save is opt-in. The browser never connects to Oracle. Landing pages load third-party badges separately from the offline editor.
