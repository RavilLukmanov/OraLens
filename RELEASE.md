# OraLens 0.2.0-dev

Development preview. See CHANGELOG.md in the source repository for unreleased changes.

## Local Oracle SQL review

SQL review, CSV and XLSX schema import, column tracing for simple CTEs and inline views, SQL comparison and formatting. No Oracle account required. The reviewer does not execute or compile SQL.

Download the ZIP for your system and extract the entire folder. Run OraLens.exe on Windows x64 or the OraLens executable on Apple silicon Macs. Keep the console open and press Ctrl+C to stop the server. These builds are unsigned. If your system blocks an executable, use the Python source distribution instead.

Try Import Data → Load Sample Schema, then open the sample NOT IN query. Expect one OL002 warning. Use only synthetic examples when reporting issues.
