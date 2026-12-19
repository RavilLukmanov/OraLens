# Release review · 19 December 2026

**Decision — retain candidate status.** [Run 62](CANDIDATE.md) passed for 81310ea on Windows x64, macOS arm64 and two Linux environments. The packaged applications passed automated self-tests. Manual acceptance on both operating systems remains open.

## Evidence from macOS

| Check | Result | Scope |
|---|---|---|
| Core unit tests | 254 passed | Includes documentation checks |
| Desktop and CI helper tests | 98 passed | Excludes HTTP integration |
| HTTP integration | 5 passed | Socket pairs, without binding a listening port |
| Synthetic SQL corpus | 740 exact matches | 370 positive and control pairs across 35 rules |
| Editor navigation, plan comparison, routine reachability | Passed | Node scripts |
| Launcher self-test | Passed from source | Includes rule inventory, elapsed time comparison, repeated calls and identifier rename |
| Interactive example | Passed | Node with simulated DOM, both states and reset |

These checks overlap. The corpus measures agreement with curated expectations. It cannot establish precision on unseen SQL. For example, OL001 may highlight intentional precedence. Reproduce with `python3 core/oralens.py core/demo.sql` and compare the two predicates with the intended business rule.

## First-run usability review

The opening toolbar offered two similar file actions. A visible hint now distinguishes code from schema definitions and reminds users to save. The import dialog explains how to try the sample and where to open SQL. The guide now covers nested archives and troubleshooting. These changes are based on inspection. Independent user testing is pending.

## Before tagging 1.0

- [x] Verify Windows and macOS package jobs and run both extracted self-tests.
- [x] Test sample import, OL002 navigation, plan switching and restart in Chrome on both packaged platforms.
- [x] Verify declaration navigation, return selection and server availability on a normal restart.
- [ ] Confirm that the default browser opens visibly on both systems.
- Classify warnings on independent examples against author intent. Add minimal synthetic regressions for reproducible errors.
- Reconcile VERSION, changelog and download instructions with the verified artifacts.

See [preflight](PREFLIGHT.md) and [corpus instructions](README.md).
