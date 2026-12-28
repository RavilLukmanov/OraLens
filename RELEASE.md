# OraLens 1.4.0

Review Oracle SQL and PL/SQL locally without connecting to a database. Choose OraLens-1.4.0-Windows-x64.zip or OraLens-1.4.0-macOS-arm64.zip. Compare the downloaded ZIP with SHA256SUMS.txt before extracting.

## What changed since 1.3.0

- Switch between two versions of each of the 25 browser examples. Solve three bilingual SQL puzzles without changing your editor contents.
- For ORA-01476, select simple divisions and distinguish literal zero from a possible zero in a column.
- For ORA-01722, select simple TO_NUMBER calls. Check an unambiguous column with a read-only draft for Oracle 12.2 or newer. Review filters and decimal settings first.
- These browser hints cannot establish which row or expression failed at runtime. The CLI rule set is unchanged.

- Reproduce the [benchmark](benchmarks/README.md) or [four diagnostic examples](docs/diagnostic-demo.md). The 25 shared rules now compare source positions in CI.
- The [VS Code preview](https://github.com/RavilLukmanov/OraLens/tree/v1.4.0/vscode) uses a separately installed CLI in an isolated Python environment. Install oralens-1.4.0.vsix from the release assets. The extension is unsigned.
- The Python analyzer has 35 rules. The interactive source hints are separate from CLI findings. The browser does not import schemas.

## Local Oracle SQL review

SQL review, CSV and XLSX schema import, column tracing for simple CTEs and inline views, SQL comparison and formatting. No Oracle account required. The reviewer does not execute or compile SQL.

Download the ZIP for your system and extract the entire folder. Run OraLens.exe on Windows x64 or the OraLens executable on Apple silicon Macs. Keep the console open and press Ctrl+C to stop the server. These builds are unsigned. If your system blocks an executable, use the Python source distribution instead.

Try Import Data → Load Sample Schema, then open the sample NOT IN query. Expect one OL002 warning. Use only synthetic examples when reporting issues.
