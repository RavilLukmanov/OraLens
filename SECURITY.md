# Security policy

OraLens is a preview. Please identify the affected commit or branch. The current review target is `main`. There is no separate maintenance schedule for historical snapshots.

## Report a suspected vulnerability

**Keep technical details out of public issues, discussions and pull requests.**

1. Check the repository's **Security** tab for **Report a vulnerability**. If available, use that private form.
2. If the form is unavailable, open an issue titled **Request for private contact**. Use only this message: “Please provide a private channel for a security report.” Wait for a maintainer to confirm a private channel before sharing details.
3. In private, include the affected commit, environment, expected behavior, observed impact and a minimal reproduction using invented inputs. Remove credentials, customer information, real schema names and local server URLs.

Coordinate disclosure with the maintainer. If credentials have already been exposed, revoke or rotate them through the issuing service promptly. Never paste them into a report.

## Local data handling

- Desktop sends SQL and selected imports to a local Python server. Keep the server on loopback. Keep the terminal launch link private. Its fragment is cleared on page load. The key is sent to the loopback server in a request header. Close the tab and stop the process after use.
- Only open trusted metadata files. Import uses temporary storage. A workbook can contain unrelated data in other sheets. Export only the five required fields into a new file.
- HTML review reports contain rule labels, severity, source positions and a UTC generation time. These can reveal review details. Inspect them before sharing.
- Review JSON reports, browser screenshots and saved SQL before sharing. They can identify database objects or include private source text.
- Keep production exports outside the working tree. Ignore patterns do not protect files Git already tracks.

For ordinary rule accuracy issues, see [Contributing](CONTRIBUTING.md).
