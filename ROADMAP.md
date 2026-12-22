# OraLens roadmap

OraLens focuses on reviewing Oracle SQL locally. The priorities below are proposals. They carry no release dates. For features already available, see the [changelog](CHANGELOG.md).

## 1.1.0 · Distribution and first review

Try the [synthetic lab](docs/examples.sql), [English site](docs/index.html) or [Russian site](docs/ru.html). Report one confusing step through the first review form.

## Next · Make reviews reproducible

1. Collect external reports with minimal synthetic examples. Reproduce each confirmed defect in a failing test before changing a rule.
2. Validate CLI wheels on supported Python versions before a PyPI release. Local packaging experiments passed two smoke tests. No PyPI release yet.
3. Improve error navigation for multi-object logs. Verify line offsets against paired English and Russian logs.


See the [architecture review](ARCHITECTURE.md) for measured results and remaining limitations.

## Then · Improve analysis

- **Structured SQL parsing.** Extend the initial OL002 CTE scope tracking to query-block aliases and derived tables. Preserve source positions and test each supported form against the current examples.
- **Oracle-specific checks.** Investigate unused declarations and implicit conversions. Distinguish findings backed by metadata from heuristics. Require a positive and negative example for each new rule.
- **Dependency exploration.** Separate physical tables from aliases and CTE names. Mark unresolved references explicitly.

## Before the first tagged release

- Verify clean installation and startup on each advertised platform. Test actual browser interactions as well as Python code.
- Document supported syntax and known limitations. Review dependencies, sample files and reports for accidental disclosure.
- Publish reproducible build instructions before distributing installers. Keep a command-line path for offline review.
- Record tested changes in a dated changelog entry and link the corresponding tag.

## How to influence priorities

Share a small synthetic example and the decision you need to make when reviewing it. See [Contributing](CONTRIBUTING.md) for the reporting workflow.
