# Technical review · 26 December 2026

## Findings and fixes

- The original comparison matched all shared codes and counts but checked the source coordinates of only one rule. Extending it to all shared rules exposed 96 position differences across OL004, OL011, OL020–OL023, OL025, OL027, OL028 and OL031. Browser diagnostics now point at the same source locations on the benchmark. Both the corpus and the smaller regression suite compare code, line and Unicode code-point column.
- The optional Desktop DOM suite still expected the old dynamic SQL caption. The corrected test checks the number of paths and continues to exercise navigation to the finding and unresolved call.
- Distribution metadata is checked separately from publication triggers. Changing the release or PyPI marker on main can start publication. Keep the markers unchanged during staging.

## Evidence and limits

The [reproduction guide](benchmarks/README.md) covers 1,000 distinct synthetic inputs. Python matched all expected lists with the sample catalog. Without metadata, 25 common checks had zero code or location differences after the fixes. Ten Python rules are outside this comparison. Passing these tests cannot establish false-positive rates on other workloads.

Local checks on macOS with Python 3.13 and XLSX support passed 267 core, 82 Desktop, 22 Action helper and 3 web regression tests. The launcher smoke test, Desktop DOM suite, diagnostic scripts, [four examples](docs/diagnostic-demo.md) and offline bundle checks also passed. The local browser process exited before Playwright could test it. Confirm Browser SQL review and both packaged platform jobs on the intended release commit before publishing.

The Desktop server listens on loopback and checks Host, Origin and a request token. The editor bridge uses an isolated Python interpreter with a size cap and timeout. The web build checks the inline script digest. These are source and regression checks, not an independent security certification. The review does not compile SQL in Oracle or establish database execution plans.

## Remaining work

- Add independently authored cases and track regressions outside the curated corpus.
- Keep the installed Python package in the interpreter selected by VS Code. Isolated mode ignores user-site packages.
- Recheck signed distribution options. The preview extension and Desktop builds are unsigned.

---

# Historical release review · 19 December 2026

**Release readiness.** Run 64 tested 9c2be48 on Windows x64, macOS arm64 and two Linux environments. The release workflow repeats these checks on the final archives before publishing.

## Evidence from macOS

| Check | Result | Scope |
|---|---|---|
| Core unit tests | 254 passed | Includes documentation checks |
| Desktop and CI helper tests | 98 passed | Excludes HTTP integration |
| HTTP integration | 6 passed | Socket pairs, without binding a listening port |
| Synthetic SQL corpus | 740 exact matches | 370 positive and control pairs across 35 rules |
| Editor navigation, plan comparison, routine reachability | Passed | Node scripts |
| Launcher self-test | Passed from source | Includes rule inventory, elapsed time comparison, repeated calls and identifier rename |
| Interactive example | Passed | Node with simulated DOM, both states and reset |

These checks overlap. The corpus measures agreement with curated expectations. It cannot establish precision on unseen SQL. For example, OL001 may highlight intentional precedence. Reproduce with `python3 core/oralens.py core/demo.sql` and compare the two predicates with the intended business rule.

## First-run usability review

The opening toolbar offered two similar file actions. A visible hint now distinguishes code from schema definitions and reminds users to save. The import dialog explains how to try the sample and where to open SQL. The guide now covers nested archives and troubleshooting. These changes are based on inspection. Independent user testing is pending.

## Release checks and follow-up

- [x] Verify Windows and macOS package jobs and run both extracted self-tests.
- [x] Test sample import, OL002 navigation, plan switching and restart in Chrome on both packaged platforms.
- [x] Verify declaration navigation, return selection and server availability on a normal restart.
- [x] Confirm the default browser completes an authenticated review before Playwright navigates on both systems. Window focus is not measured.
- Classify warnings on independent examples against author intent. Add minimal synthetic regressions for reproducible errors.
- [x] Align VERSION, changelog and download instructions for 1.0.0.

See [preflight](PREFLIGHT.md) and [corpus instructions](README.md).
