# OraLens Core · first preview

Core reviews SQL locally without executing it or contacting a database.
Desktop is planned as a separate interface to the same findings.

From the repository root with Python 3.9+ (no packages required):

```sh
python3 core/oralens.py core/demo.sql
python3 -m unittest discover -s core -v
```

## OL001 · Mixed AND and OR in WHERE

Expect one warning at line 6, column 3. Imagine an unavailable History
book. The first query includes it because AND binds more tightly than OR.
The second query excludes it. Either query might be intentional, so Core
never rewrites it. Try grouping the two categories in the first query
and rerun the analyzer. Expect no warnings.

Import `analyze(sql)` from oralens.py to get a list of findings with a
code, one-based line and column, and an English message.

This token-based prototype checks simple WHERE groups only. It skips CASE
expressions and does not validate syntax, JOIN conditions, PL/SQL or dynamic
SQL. Complex Oracle syntax can produce missed or incorrect warnings.

Use synthetic examples only in public reports. Include expected and actual
warnings and your Python version. Never attach production SQL or data.

## Offline column metadata

Run from the repository root:

```sh
python3 core/metadata.py core/columns.csv
# Optional Excel support
python3 -m pip install openpyxl
python3 core/metadata.py columns.xlsx
```

The example reports 1 schema, 2 tables, 5 columns and 2 nullable columns.
To try Excel, open columns.csv and save it as columns.xlsx in the project
root. Use trusted local files only. Keep real exports outside the repository.

Export the following fields as plain text in the first worksheet or a UTF-8
CSV (comma, semicolon or tab). Header order is flexible. Extra fields are
ignored. Preserve identifier case. NULLABLE must be Y or N.

```sql
SELECT owner, table_name, column_name, data_type, nullable
FROM all_tab_columns
WHERE owner = 'DEMO'
ORDER BY table_name, column_id;
```

From the core directory, call `from metadata import load_metadata`, then
`load_metadata("columns.csv")[("DEMO", "BOOKS", "AUTHOR_ID")].nullable`.
The catalog lives in memory only. OL001 does not use it. Indexes and
constraints are outside this preview.
