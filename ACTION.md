# OraLens for GitHub Actions

Review committed Oracle SQL in pull requests on GitHub-hosted Ubuntu runners with Git and Python 3.9+. No Oracle connection, API key or extra Python packages are needed.

## Add a workflow

Save this as `.github/workflows/oralens.yml` in the repository containing SQL. Replace `user` with the owner of the OraLens repository. The example pins the revision containing OL014–OL019. The older v0.1.0 Desktop release does not contain action.yml.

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
      - uses: user/OraLens@f889b7d55c16a84a2619bf3560a53ce146d855fb4776a3999620862918de8ea8
        with:
          fail-on-findings: 'false'
```

Supported extensions are .sql, .pls, .plsql, .pkb, .pks, .prc and .fnc, regardless of case. The six checks OL014–OL019 do not require a schema.

With a full checkout, the action compares the pull request head to the merge base with the target branch. It reviews each changed SQL file in full. Pre-existing issues in that file can be reported. Deleted paths, submodules, symlinks, untracked files and local edits are excluded. Outside pull requests, omit the base to scan all tracked SQL files in HEAD.

## Verify the result

Add a synthetic file called `example.sql` in a test branch and open a pull request.

```sql
SELECT title FROM books WHERE author_id = NULL;
```

Expect OL005 in the job log and one finding in the job summary. Replace `= NULL` with `IS NULL` and push again. Expect zero findings for this file. GitHub may show annotations directly on changed lines. Review the Actions job for the full count.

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
