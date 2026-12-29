# Contributing to OraLens

A small query that exposes a missed warning or a false alarm is a useful first contribution. You can report one without installing Oracle or writing Python.

## Choose an issue form

Select **Issues → New issue** and choose the closest match.

| Form | When to use it |
| --- | --- |
| Bug report | A command, import or editor action fails. |
| Rule accuracy | An existing rule misses a problem, flags safe SQL or points to the wrong location. |
| Feature request | A workflow or interface could be improved. |
| New analysis rule | A new check would catch a distinct Oracle SQL risk. Include both a triggering and a quiet example. |

For a private contact request, follow [SECURITY.md](SECURITY.md) and use a blank issue only if instructed. Do not describe a vulnerability publicly.

## Report a rule problem

Check [the rule reference](core/README.md) and existing issues first. For a possible security problem, use [the security policy](SECURITY.md).

For a regular bug, open an issue with the smallest synthetic input that reproduces it. Include the commit, Python version, OS, and browser if relevant. State the expected and actual rule IDs and positions. For OL002, include only the invented column definitions needed to reproduce the behavior.

For example, a test of OL001 should distinguish these two cases:

```sql
SELECT * FROM books WHERE a = 1 OR b = 2 AND c = 3;
SELECT * FROM books WHERE (a = 1 OR b = 2) AND c = 3;
```

Expect a warning for the first query only. The grouping in the second query is explicit. Never submit production queries, real schema exports, local session URLs or credentials.

## Make a change

1. Fork the repository. Copy the HTTPS URL of your fork from **Code**.
2. Clone your fork of [RavilLukmanov/OraLens](https://github.com/RavilLukmanov/OraLens) using the copied HTTPS URL. Start from the latest `main`. The optional GitHub CLI can do both steps in one command:

```sh
gh repo fork RavilLukmanov/OraLens --clone
cd OraLens
git switch -c fix/grouping-check
python3 -m venv .venv
```

Activate the environment with `source .venv/bin/activate` on macOS or Linux. In Windows PowerShell, create it with `py -3 -m venv .venv` and activate it with `.venv\Scripts\Activate.ps1`.

## Check your work

Use Python 3.9 or later. Run both suites from the repository root in the active environment.

```sh
python -m unittest discover -s core -v
python -m unittest test_desktop -v
```

Without openpyxl, the workbook test is skipped. For XLSX changes, run `python -m pip install openpyxl==3.1.5` and repeat both suites. For UI changes, run `python desktop.py` and exercise the changed controls with the demo files. The server tests do not check browser layout.

| Change | Where to start | Evidence to include |
| --- | --- | --- |
| Review rule | `core/oralens.py` | One triggering query and one similar query that stays quiet |
| Schema import | `core/metadata.py` | A synthetic valid input and a malformed input |
| Formatting | `core/formatter.py` | Preserved literals and stable output after a second pass |
| Desktop | `desktop.py`, `desktop.html` | Reproduction steps and browser version |

## Open a pull request

Review `git status --short` and `git diff --cached` before committing. Stage specific files. Keep the change focused, explain its limits and list the tests you ran. Target `main`. Update the relevant guide and the [Unreleased section](CHANGELOG.md) for user-visible changes. Use English for project documentation and interface text.

OraLens uses the [Apache License 2.0](LICENSE). Submit only code and examples you have permission to share.

## Keep examples reproducible

For each rule, link a synthetic SQL file from its README table row. Update the rule reference, Desktop labels and counts, paired corpus and Action guide. Pin the Action to a commit containing the implementation. Run `python3 -m unittest discover -s core -p test_documentation.py` from the repository root. CI includes these checks in the core suite. The tests review SQL text without a database connection.

## Optional review panel test

From a trusted checkout, use Node.js 24 and Python 3. This test runs the local page in jsdom with a Python review adapter, then checks the exported HTML in a second DOM. It does not test native browser downloads. The Desktop app does not require Node.

```sh
deps=$(mktemp -d)
npm install --prefix "$deps" --ignore-scripts jsdom@31.3.0
NODE_PATH="$deps/node_modules" node tools/test_review_panel.cjs
```
