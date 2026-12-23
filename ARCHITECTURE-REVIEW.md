# OraLens 1.2 review

Reproduce the checks from the repository root with Python 3.9+ and Node 22.
Run `python3 -m unittest discover -s core`, `python3 -m unittest test_desktop` and `python3 tools/compare_engines.py`.
The last command compares finding codes and multiplicities for 25 shared rules across 740 synthetic inputs.
Five procedural deletes trigger an additional OL026 warning in the browser. The test locks those differences explicitly.
Locations, explanations, schema checks and general SQL equivalence are outside its scope.

## Incremental extraction plan

1. Extract the browser tokenizer and rules into source modules. Run corpus checks against the generated HTML.
2. Separate desktop transport, rendering and local state behind tested interfaces.
3. Bundle both entry points as offline files, regenerate CSP hashes and fail CI on stale output. Verify offline startup before switching builds.
The diagram below is a dependency inventory, not a coverage claim.

| Path | Risk | Regression check |
| --- | --- | --- |
| tools/review_ci.py → analyze → analyze_source → dynamic_sql.review_sites | A change to nested SQL offsets affects CLI and Desktop findings | core/test_lineage.py and test_desktop.py |
| column_sources → resolve_tree → parse_statement | Alias changes can change metadata-based findings | Compare nullable and mandatory subquery projections |
| oralens.catalog_references ↔ aliases.column_sources | The late import in oralens avoids a module initialization cycle | Move common reference parsing into a separate module before changing imports |
| docs/review.html → readErrors → diagnosis cards | Separate JavaScript rules can diverge from Python. Stack frames can refer to another object | tools/check_web_review.py checks position, first cause and unchanged SQL |
| VS Code → isolated Python → analyze | Missing package, stale diagnostics or Unicode column drift | tools/test_vscode.cjs checks the installed package and UTF-16 offsets |

The VS Code preview is limited to schema-free analysis. Review on save is opt-in. The browser never connects to Oracle. Landing pages load third-party badges separately from the offline editor.
