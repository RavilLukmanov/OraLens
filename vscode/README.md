# OraLens Local

Install Python 3.9+ and run `python3 -m pip install oralens` in a dedicated environment.
Set **OraLens › Python** to the absolute path of that environment's Python executable.
The interpreter runs in isolated mode so user-site packages are ignored.

Open a trusted workspace. Run **OraLens: Review Active SQL** from the Command Palette.
Try `SELECT 1 FROM dual WHERE 1 = NULL;` and inspect OL005 in Problems.
Change the predicate to IS NULL and run again. Editing clears old results.
Enable `oralens.onSave` to review saved SQL and PL/SQL files automatically.

The extension sends the current text to a local Python child over stdin. It never executes SQL.
No schema is loaded. At most 500 warnings are displayed per document (1 MB, 15 seconds).
To build from source, run `npx @vscode/vsce package --no-dependencies` in vscode/ with a copy of the repository LICENSE.

[Download the preview VSIX](../downloads/oralens-1.2.0.vsix). Use **Extensions: Install from VSIX** in VS Code. This preview is unsigned and has no Marketplace listing.
