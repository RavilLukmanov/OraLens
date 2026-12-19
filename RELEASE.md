# OraLens 1.0.0-rc.1

First release candidate for testing. The stable download remains v0.1.0. Candidate archives are distributed through the Package OraLens workflow artifacts.

This build includes 35 review rules, local PL/SQL navigation, dependency tracing and plan comparison. Findings are advisory. Dynamic SQL and indirect references may be incomplete.

## Acceptance checks

On each supported system, open the extracted app and confirm that the browser opens locally. Run the sample below, click OL002 and verify the editor selects NOT in the first query. Open Execution Plans and load sample plans. Verify both plans appear. Stop the console and reopen the app to check startup again.

Report the OS, version, steps, expected result and observed result with a small synthetic example. Include no private code, schema exports or execution plans.

## Local Oracle SQL review

SQL review, CSV and XLSX schema import, column tracing for simple CTEs and inline views, SQL comparison and formatting. No Oracle account required. The reviewer does not execute or compile SQL.

Download the ZIP for your system and extract the entire folder. Run OraLens.exe on Windows x64 or the OraLens executable on Apple silicon Macs. Keep the console open and press Ctrl+C to stop the server. These builds are unsigned. If your system blocks an executable, use the Python source distribution instead.

Try Import Data → Load Sample Schema, then open the sample NOT IN query. Expect one OL002 warning. Use only synthetic examples when reporting issues.
