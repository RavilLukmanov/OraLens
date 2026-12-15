# OraLens 0.2.0 development checks

The comparison starts at df496a0c. All examples are synthetic. The first 154 Python tests passed before the review. Six of ten new regression tests failed on that baseline.

## Repeat the checks

Run these commands from the repository root with Python 3.13 and openpyxl installed. See [build instructions](BUILD.md) for browser and packaged checks.

```sh
python -m unittest discover -s core
python -m unittest test_desktop tools.test_review_ci
python -m tools.screenshots
```

Check OL005 with identifiers containing $ and #, dependencies after JOIN ... ON followed by a comma, and malformed plan headers or interrupted rows. In Desktop, reject invalid UTF-8, round-trip a BOM and CRLF, and navigate 205 findings across three pages. Confirm that JSON exports all 205.

## Timing observations

Medians in milliseconds over five calls on one Mac, before and after the review fixes. These are local observations, excluding HTTP, serialization and browser rendering.

| Synthetic workload | Before | After |
| --- | ---: | ---: |
| 4,000 statements without a schema | 158.49 | 165.39 |
| 4,000 statements with the demo schema | 152.46 | 156.73 |
| 6,000 lines of dependencies, capped at 2,000 references | 32.25 | 32.75 |
| Two sample plans | 0.05 | 0.05 |

The small increases warrant repeat measurements on other machines. Pagination limits rendered cards. The server still produces the complete review in memory.

## Before a stable release

- Verify an extracted build on each target OS outside CI. Binaries are unsigned.
- Ask independent Oracle users to reproduce the examples and report false positives using synthetic SQL. No live Oracle validation was performed in this review.
- Check results against a current schema. A partial catalog can change findings.
- Keep browser behavior under test while separating editor, file handling and review rendering in desktop.html. Check rule descriptions for drift across Desktop and CI.
- Review release notes and follow the manual publishing steps in BUILD.md.
