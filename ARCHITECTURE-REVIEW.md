# OraLens 1.2 review

SpannerCG traces on the local 1.0 checkout were cross-checked against the 1.1 Python sources.
The diagram below is a dependency inventory, not a coverage claim.

| Path | Risk | Regression check |
| --- | --- | --- |
| tools/review_ci.py → analyze → analyze_source → dynamic_sql.review_sites | A change to nested SQL offsets affects CLI and Desktop findings | core/test_lineage.py and test_desktop.py |
| column_sources → resolve_tree → parse_statement | Alias changes can change metadata-based findings | Compare nullable and mandatory subquery projections |
| oralens.catalog_references ↔ aliases.column_sources | The late import in oralens avoids a module initialization cycle | Move common reference parsing into a separate module before changing imports |
| docs/review.html → readErrors → diagnosis cards | Separate JavaScript rules can diverge from Python. Stack frames can refer to another object | tools/check_web_review.py checks position, first cause and unchanged SQL |
| VS Code → isolated Python → analyze | Missing package, stale diagnostics or Unicode column drift | tools/test_vscode.cjs checks the installed package and UTF-16 offsets |

The VS Code preview is limited to schema-free analysis. Review on save is opt-in. The browser never connects to Oracle. Landing pages load third-party badges separately from the offline editor.
