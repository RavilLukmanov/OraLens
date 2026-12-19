# OraLens 1.0.0-rc.1 · Test invitation

Can you explain why two similar NOT IN queries produce just one warning? Try the built-in example and tell us where you got stuck. No Oracle account, personal SQL or schema export is needed.

## Get the candidate

Sign in to GitHub and open **Actions → Package OraLens → Run 62** for commit `81310ea`. Choose the artifact for your platform. GitHub stores these downloads temporarily. If unavailable, check out that commit and follow the [source instructions](DESKTOP.md#run-from-source).

GitHub reports these SHA-256 digests for the outer artifact ZIPs. Compare before unpacking with `Get-FileHash -Algorithm SHA256 .\OraLens-Windows-x64.zip` in PowerShell or `shasum -a 256 OraLens-macOS-arm64.zip` on macOS. If the digest differs, stop and check the run and file name.

| Artifact | SHA-256 |
|---|---|
| OraLens-Windows-x64 | `7f2c8143ea58554f13018ed836b76050387a3aaca492d4867b92a7df98dde3e1` |
| OraLens-macOS-arm64 | `2e7465a1206097629d9217626460d90c2a89a5a23e289aa54bfda6a5ee8ef557` |

Extract both ZIP layers. Keep the application folder intact. Open OraLens.exe on Windows or run `./OraLens` from the extracted application folder in Terminal on Apple silicon. These builds are unsigned. If blocked, use the Python source.

## Five-minute walkthrough

1. Choose **Import Data → Load Sample Schema**. Check that five columns appear.
2. Choose **Open sample NOT IN query**. Click **OL002**. The editor should select NOT in the first statement.
3. Compare the subquery columns. BOOKS.AUTHOR_ID allows NULL. AUTHORS.AUTHOR_ID does not. A single NULL can exclude otherwise unmatched authors.
4. Choose **Execution Plans → Load sample plans**. Compare estimated rows and actual rows. Look for an operation with a ratio of 20.
5. In a new tab paste `declare v_total number; begin v_total := 3; end;`. Select the second v_total and choose Definition. Check that the first occurrence is selected. Choose Back to restore the previous selection.
6. Stop the console with Ctrl+C. Reopen the app and confirm that the editor loads.

## Share feedback

Choose **Issues → New issue → First review feedback**. Mention the last step reached and one improvement. Everything in the issue is public. Omit files, local URLs, screenshots and private data.

Run 62 passed automated checks for Windows x64 and macOS arm64, including a self-test of each extracted archive. Chrome opened each extracted executable, loaded the sample schema, selected NOT through OL002, switched to Plan B, checked Definition and Back, and verified a fresh session after launching without flags. This does not verify the OS default browser window. Both Linux test jobs passed. Interactive acceptance on both packaged platforms remains open. This candidate has no stable release tag.
