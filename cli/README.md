# OraLens CLI

Review Oracle SQL and PL/SQL locally without connecting to a database.
Install with `python -m pip install oralens` or `python -m pip install "oralens[xlsx]"` for Excel metadata.

Save `SELECT 1 FROM dual WHERE 1 = NULL;` as example.sql and run
`oralens example.sql`. OL005 explains why a NULL check needs IS NULL.
For schema checks, run `oralens example.sql --metadata columns.csv`.
See [sample metadata](https://github.com/RavilLukmanov/OraLens/blob/main/core/columns.csv).
Use `--encoding cp1251` for legacy Cyrillic SQL files.

Findings are advisory by default (exit status 0). The unreleased repository source supports `--fail-on-findings` for CI: any finding exits 1, no findings exits 0, and invalid input exits 2. Run `python3 core/oralens.py example.sql --fail-on-findings` from a checkout containing this change. The published PyPI 1.3.0 CLI does not yet support the flag. A clean report does not establish SQL validity.
The CLI does not execute SQL. Desktop and browser tools are separate.
