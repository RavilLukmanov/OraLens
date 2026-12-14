# OraLens roadmap

OraLens focuses on reviewing Oracle SQL locally. The priorities below are proposals. They carry no release dates. For features already available, see the [changelog](CHANGELOG.md).

## Next · Make reviews reproducible

- **Issue and pull request templates.** Collect synthetic input, rule ID, expected behavior and environment. Direct security reports to the [private reporting instructions](SECURITY.md).
- **First-run guide.** Show the editor and schema workflow with synthetic data. A new user should be able to reproduce OL002 without Oracle.
- **Architecture review.** Map the boundaries between tokenization, rule evaluation, formatting and Desktop. Record failure cases before replacing working code.

## Then · Improve analysis

- **Structured SQL parsing.** Start with nested SELECTs and common table expressions. Preserve source positions and test each supported form against the current examples.
- **Oracle-specific checks.** Investigate unused declarations and implicit conversions. Distinguish findings backed by metadata from heuristics. Require a positive and negative example for each new rule.
- **Dependency exploration.** Separate physical tables from aliases and CTE names. Mark unresolved references explicitly.

## Before the first tagged release

- Verify clean installation and startup on each advertised platform. Test actual browser interactions as well as Python code.
- Document supported syntax and known limitations. Review dependencies, sample files and reports for accidental disclosure.
- Publish reproducible build instructions before distributing installers. Keep a command-line path for offline review.
- Record tested changes in a dated changelog entry and link the corresponding tag.

## How to influence priorities

Share a small synthetic example and the decision you need to make when reviewing it. See [Contributing](CONTRIBUTING.md) for the reporting workflow.
