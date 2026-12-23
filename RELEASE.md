# OraLens 1.2.0-rc.1

Review Oracle SQL and PL/SQL locally without connecting to a database. Choose OraLens-1.2.0-rc.1-Windows-x64.zip or OraLens-1.2.0-rc.1-macOS-arm64.zip. Compare the downloaded ZIP with SHA256SUMS.txt before extracting.

## What changed since 1.1.0

- Paste a PL/SQL Developer message to preview the reported source and compare illustrative fixes for 30 Oracle errors. Verify the object and line before editing.
- [VS Code preview](vscode/README.md) runs the installed CLI in an isolated Python process. The extension is separate from Desktop.
- The [CLI](https://pypi.org/project/oralens/) remains independently versioned at 1.1.0.
- [Online review](https://ravillukmanov.github.io/OraLens/review.html) now includes 25 SQL checks, 50 Oracle error explanations, source navigation, plan review and local Excel export.
- Try the [Russian landing page](https://ravillukmanov.github.io/OraLens/ru.html), [25-second demo](https://ravillukmanov.github.io/OraLens/demo.mp4) and [synthetic SQL lab](https://ravillukmanov.github.io/OraLens/examples.sql).
- Desktop retains the 35-rule analyzer. The browser features are available separately. No PyPI installation is required.

## Local Oracle SQL review

SQL review, CSV and XLSX schema import, column tracing for simple CTEs and inline views, SQL comparison and formatting. No Oracle account required. The reviewer does not execute or compile SQL.

Download the ZIP for your system and extract the entire folder. Run OraLens.exe on Windows x64 or the OraLens executable on Apple silicon Macs. Keep the console open and press Ctrl+C to stop the server. These builds are unsigned. If your system blocks an executable, use the Python source distribution instead.

Try Import Data → Load Sample Schema, then open the sample NOT IN query. Expect one OL002 warning. Use only synthetic examples when reporting issues.
