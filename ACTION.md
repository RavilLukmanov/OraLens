# OraLens for GitHub Actions

Review committed Oracle SQL in pull requests on GitHub-hosted Ubuntu runners with Git and Python 3.9+. No Oracle connection, API key or extra Python packages are needed.

## Add a workflow

Save this as `.github/workflows/oralens.yml` in the repository containing SQL. Current source supports OL001–OL035. For the newest rules use the example on `main`; for controlled CI, replace `main` with the full SHA of a reviewed commit and update it deliberately.

```yaml
name: Review changed Oracle SQL
on:
  pull_request:
    paths:
      - '**/*.[sS][qQ][lL]'
      - '**/*.[pP][lL][sS]'
      - '**/*.[pP][lL][sS][qQ][lL]'
      - '**/*.[pP][kK][bB]'
      - '**/*.[pP][kK][sS]'
      - '**/*.[pP][rR][cC]'
      - '**/*.[fF][nN][cC]'
permissions:
  contents: read
jobs:
  review:
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803
        with:
          ref: ${{ github.event.pull_request.head.sha }}
          fetch-depth: 0
          persist-credentials: false
      - uses: RavilLukmanov/OraLens@main
        with:
          fail-on-findings: 'false'
```

For a reproducible installation, pin a tested immutable commit instead of the moving `main` reference. Verify the commit and its CI results before changing the pin.

Supported extensions are .sql, .pls, .plsql, .pkb, .pks, .prc and .fnc, regardless of case. 30 checks run without a schema, including OL032–OL035.

With a full checkout, the action compares the pull request head to the merge base with the target branch. It reviews each changed SQL file in full. Pre-existing issues in that file can be reported. Deleted paths, submodules, symlinks, untracked files and local edits are excluded. Outside pull requests, omit the base to scan all tracked SQL files in HEAD.

## Verify the result

Add a synthetic file called `example.sql` in a test branch and open a pull request.

```sql
SELECT title FROM books WHERE author_id = NULL;
```

Expect OL005 in the job log and one finding in the job summary. Replace `= NULL` with `IS NULL` and push again. Expect zero findings for this file. GitHub may show annotations directly on changed lines. Review the Actions job for the full count.

To verify OL026, use [dml_scope.sql](core/dml_scope.sql) as the only changed SQL file in a review-only test repository. Never execute it or include it in a deployment. Expect four OL026 annotations at lines 2, 3, 10 and 11. The messages omit SQL text. The action reads committed files only.

Change only [dynamic_review.sql](core/dynamic_review.sql) to verify OL005 at
line 7, column 37 in the defining literal. Runtime-dependent SQL is skipped. Partial templates and test values are available only in Desktop. CI never requests simulated values.
Annotations contain static rule descriptions and source locations.

Change only [plan_review.sql](core/plan_review.sql) to check OL009 on line 2, OL035 on lines 6 and 8, and OL017 on line 14.

For PL/SQL review, change only [handler_status.sql](core/handler_status.sql), [cursor_scope.sql](core/cursor_scope.sql) and [select_scope.sql](core/select_scope.sql). Expect OL032, OL033 and OL034 respectively on line 2. No sample catalog is required.

For SELECT review, change only [tagged_union.sql](core/tagged_union.sql), [scalar_review.sql](core/scalar_review.sql) and [grouped_distinct.sql](core/grouped_distinct.sql). Each file should produce a single annotation on line 2 for OL029, OL030 and OL031 respectively.

For aggregate review, change only [aggregate_division.sql](core/aggregate_division.sql) and [aggregate_not_in.sql](core/aggregate_not_in.sql). Expect OL027 and OL028 on line 2 of their respective files, with or without the sample catalog.

## Inputs and outputs

| Input | Default | Effect |
| --- | --- | --- |
| base-sha | PR base SHA | Override with a full commit SHA. Missing history stops the check. |
| fail-on-findings | false | Set to 'true' to fail the step on any finding. This includes performance hints. Branch protection is configured separately. |
| schema | empty | Repository-relative path to a synthetic UTF-8 CSV in HEAD. Enables OL002, OL006–OL008 and OL010. |

The step exposes numeric `files` and `findings` outputs. For example, assign `id: review` to the action step and use `${{ steps.review.outputs.findings }}` in a later step. The first ten findings produce annotations. The total includes every finding. Invalid inputs and incomplete checks fail even in advisory mode. Limits are 250 SQL files and 2 MiB per file including the CSV. Use UTF-8.

## Data handling

The runner reads committed blobs. Annotations contain paths, positions, codes and fixed descriptions. They omit SQL text and catalog values. GitHub receives the checkout and job logs. Keep private schemas and confidential SQL out of public repositories. Use a read-only token, no secrets and the pull_request event. The in-repository workflow uses the local action to test changes to OraLens itself.

The sample tests on push intentionally include problematic SQL. Their findings exercise the rules and do not indicate failures in the tool.
