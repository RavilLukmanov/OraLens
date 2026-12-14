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
