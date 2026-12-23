# OraLens 1.2.0

Review Oracle SQL and PL/SQL locally without connecting to a database. Choose OraLens-1.2.0-Windows-x64.zip or OraLens-1.2.0-macOS-arm64.zip. Compare the downloaded ZIP with SHA256SUMS.txt before extracting.

## What changed since 1.1.0

- Paste a PL/SQL Developer message to preview the reported source and compare illustrative fixes for 30 Oracle errors. Verify the object and line before editing.
- [VS Code preview](https://github.com/RavilLukmanov/OraLens/tree/v1.2.0/vscode) runs the installed CLI in an isolated Python process. Install the unsigned oralens-1.2.0.vsix with Extensions: Install from VSIX and configure the Python interpreter.
- The [CLI](https://pypi.org/project/oralens/) now identifies both sides of OL010 comparisons when the catalog resolves them.
- [Online review](https://ravillukmanov.github.io/OraLens/review.html) now includes 25 SQL checks, 100 English and Russian Oracle error explanations, source navigation, plan review and local Excel export.
- Try the [Russian landing page](https://ravillukmanov.github.io/OraLens/ru.html), [25-second demo](https://ravillukmanov.github.io/OraLens/demo.mp4) and [synthetic SQL lab](https://ravillukmanov.github.io/OraLens/examples.sql).
- Desktop retains the 35-rule analyzer. The browser features are available separately. No PyPI installation is required.

## Local Oracle SQL review

SQL review, CSV and XLSX schema import, column tracing for simple CTEs and inline views, SQL comparison and formatting. No Oracle account required. The reviewer does not execute or compile SQL.

Download the ZIP for your system and extract the entire folder. Run OraLens.exe on Windows x64 or the OraLens executable on Apple silicon Macs. Keep the console open and press Ctrl+C to stop the server. These builds are unsigned. If your system blocks an executable, use the Python source distribution instead.

Try Import Data → Load Sample Schema, then open the sample NOT IN query. Expect one OL002 warning. Use only synthetic examples when reporting issues.
