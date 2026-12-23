# OraLens Local

Install Python 3.9+ and run `python3 -m pip install oralens` in a dedicated environment.
Set **OraLens › Python** to the absolute path of that environment's Python executable.
The interpreter runs in isolated mode so packages installed with `pip install --user` are ignored.
On macOS or Linux, run `python3 -m venv ~/.venvs/oralens` followed by
`~/.venvs/oralens/bin/python -m pip install oralens`. Set `oralens.python` to the absolute path printed by
`~/.venvs/oralens/bin/python -c "import sys; print(sys.executable)"`.

Open a trusted workspace. Run **OraLens: Review Active SQL** from the Command Palette.
Try `SELECT 1 FROM dual WHERE 1 = NULL;` and inspect OL005 in Problems.
Change the predicate to IS NULL and run again. Editing clears old results.
Enable `oralens.onSave` to review saved SQL and PL/SQL files automatically.

The extension sends the current text to a local Python child over stdin. It never executes SQL.
No schema is loaded. At most 500 warnings are displayed per document (1 MB, 15 seconds).
To build from source, run `npx @vscode/vsce package --no-dependencies` in vscode/ with a copy of the repository LICENSE.

[Download the preview VSIX](https://github.com/RavilLukmanov/OraLens/releases/tag/v1.2.0). Use **Extensions: Install from VSIX** in VS Code. This preview is unsigned and has no Marketplace listing.
