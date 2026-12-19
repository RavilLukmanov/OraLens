# OraLens 1.0.0

Review Oracle SQL and PL/SQL locally without connecting to a database. Choose OraLens-1.0.0-Windows-x64.zip or OraLens-1.0.0-macOS-arm64.zip. Compare the downloaded ZIP with SHA256SUMS.txt before extracting.

## What changed since 0.1.0

- Review 35 rules, including 30 that work without schema metadata.
- Trace dependencies, jump to definitions and return to the previous selection.
- Compare pasted DBMS_XPLAN output and explore differences in estimated and actual rows.
- If the system browser fails to open, use the private local link in the console.

This build includes 35 review rules, local PL/SQL navigation, dependency tracing and plan comparison. Findings are advisory. Dynamic SQL and indirect references may be incomplete.

## Try the editor

On each supported system, open the extracted app and confirm that the browser opens locally. Run the sample below, click OL002 and verify the editor selects NOT in the first query. Open Execution Plans and load sample plans. Verify both plans appear. Stop the console and reopen the app to check startup again.

Report the OS, version, steps, expected result and observed result with a small synthetic example. Include no private code, schema exports or execution plans.

## Local Oracle SQL review

SQL review, CSV and XLSX schema import, column tracing for simple CTEs and inline views, SQL comparison and formatting. No Oracle account required. The reviewer does not execute or compile SQL.

Download the ZIP for your system and extract the entire folder. Run OraLens.exe on Windows x64 or the OraLens executable on Apple silicon Macs. Keep the console open and press Ctrl+C to stop the server. These builds are unsigned. If your system blocks an executable, use the Python source distribution instead.

Try Import Data → Load Sample Schema, then open the sample NOT IN query. Expect one OL002 warning. Use only synthetic examples when reporting issues.
