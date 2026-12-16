# OraLens review architecture

## Data flow

Desktop serves a local page on loopback. A review request carries SQL and optionally a schema export. Desktop decodes the export into a temporary file for the metadata loader. Treat SQL, exports and downloaded reports as private. Use synthetic fixtures in issues and tests.

The CLI and Desktop share the same review engine. A Source holds the original SQL, masked text, date information and a line index. Desktop reuses the masked text for overview counts. Rules map offsets back to the original text. The engine does not execute SQL or validate it against Oracle.

Formatting has its own lexer and compares token signatures before returning a preview. This check cannot prove semantic equivalence. Compare SQL works on lines and includes whitespace.

## Evidence and limits

- OL002 streams masked tokens up to each simple NOT IN candidate. A stack tracks WITH names by parenthesis depth. Unknown headers suppress unqualified lookup within their scope. Schema-qualified references remain eligible.
- OL005 recognizes a parenthesized NULL on the right and skips direct concatenations. OL004 defers to OL005 for the same direct NULL comparison. More complex expressions need scope-aware parsing.
- The local page uses a fresh script nonce per response. Tests check the response headers and markup. The Chromium suite exercises editor actions, file handling and review navigation using synthetic examples. Oracle execution is outside the static analyzer.
- Desktop processes requests serially. Large imports can delay other actions. The 12 MB request limit, 64 MiB declared ZIP expansion limit and worksheet dimensions bound different inputs. They do not cap Python memory. Measure import memory separately before raising limits.

## Reproducing the review benchmark

Run `python3 -m benchmarks.review` from the repository root. The test measures desktop.review without a catalog, HTTP, JSON serialization or browser rendering. Each repeated query produces two findings. Values below are medians of three runs on one machine with Python 3.13. They are observations, not CI thresholds.

| Statements | Findings | Before | Shared source and line index |
| ---: | ---: | ---: | ---: |
| 1,000 | 2,000 | 114 ms | 44 ms |
| 4,000 | 8,000 | 845 ms | 164 ms |

For a baseline comparison, run the same benchmark module with the previous engine and Desktop code. The repeated input does not represent nested queries or large schemas.

## Dependency Explorer

The dependencies request is separate from review and uses only the active SQL text. It reuses the length-preserving mask and line index. The scanner records the current routine and parenthesis context, resets CTE visibility at each statement and assigns a declaration position to each CTE. Responses are capped at 2,000 references. Desktop discards stale responses when the editor changes. Map filters and pagination run locally in the page.

## Next change

Desktop now reuses the CTE visibility check for a separate, read-only SELECT alias map. The lineage pass visits groups in closing order. Derived outputs are mapped only when every item resolves to one physical column. OL006–OL008 accept complete output maps alongside physical sources. OL002 still uses physical catalog nullability only. Compare rule codes and source positions against existing fixtures before migrating another rule. Keep formatting independent until token preservation is covered for the new lexer.
