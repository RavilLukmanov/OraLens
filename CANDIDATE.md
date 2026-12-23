# OraLens 1.2.0 · First review

## Choose your download

Open the repository’s Releases page and select v1.2.0. Download SHA256SUMS.txt and the ZIP matching your platform. Compare the hash with the line for your archive. Stop if it differs.

- Windows x64 in PowerShell — `Get-FileHash -Algorithm SHA256 .\OraLens-1.2.0-Windows-x64.zip`
- Apple silicon in Terminal — `shasum -a 256 OraLens-1.2.0-macOS-arm64.zip`

Extract the entire ZIP. Open OraLens.exe on Windows or run `./OraLens` from the extracted application folder in Terminal on Apple silicon. These builds are unsigned. If blocked, use the [source instructions](DESKTOP.md#run-from-source).

## Five-minute walkthrough

1. Choose **Import Data → Load Sample Schema**. Check that five columns appear.
2. Choose **Open sample NOT IN query**. Click **OL002**. The editor should select NOT in the first statement.
3. Compare the subquery columns. BOOKS.AUTHOR_ID allows NULL. AUTHORS.AUTHOR_ID does not. A single NULL can exclude otherwise unmatched authors.
4. Choose **Execution Plans → Load sample plans**. Compare estimated rows and actual rows. Look for an operation with a ratio of 20.
5. In a new tab paste `declare v_total number; begin v_total := 3; end;`. Select the second v_total and choose Definition. Check that the first occurrence is selected. Choose Back to restore the previous selection.
6. Stop the console with Ctrl+C. Reopen the app and confirm that the editor loads.

## Share feedback

Choose **Issues → New issue → First review feedback**. Mention the last step reached and one improvement. Everything in the issue is public. Omit files, local URLs, screenshots and private data.
