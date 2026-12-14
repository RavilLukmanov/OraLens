# OraLens Desktop preview

From the repository root run `python3 desktop.py` with Python 3.9+.
For XLSX use an environment with openpyxl installed. No packages are needed for CSV.
The default browser opens a local editor. If necessary copy the terminal URL.
Keep the terminal open. Stop with Ctrl+C. Closing the tab alone does not stop Python.

The sample shows OL004 and OL005. Click a finding to select its location.
Open a UTF-8 SQL file or paste SQL. Press Cmd/Ctrl+Enter after edits.
Try core/not_in.sql with core/columns.csv to enable OL002.
Load trusted metadata only. The combined encoded request limit is 12 MB.
The server binds to loopback and writes metadata to a temporary directory
during import. SQL is reviewed in memory, never executed. Browser extensions
may access page contents. Use synthetic data for testing.
There is no autosave. Copy edits before closing or reloading.

Run tests with `python3 -m unittest test_desktop` and
`python3 -m unittest discover -s core`.
