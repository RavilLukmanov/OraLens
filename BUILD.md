# Building OraLens

Start in a clean source checkout with Python 3.13 in a fresh virtual environment. Use the same architecture as the desired target.

```sh
python -m pip install pyinstaller==6.16.0 openpyxl==3.1.5 et-xmlfile==2.0.0
python -m unittest discover -s core
python -m unittest test_desktop
```

## Automated checks

Package OraLens runs the shared test matrix on pushes to main and `release/**` and on manual dispatch. Every Excel-enabled job runs the launcher self-test from source. Each native runner builds its archive after its own tests pass, without waiting for a second runner. Publication waits for every matrix job to succeed. Each extracted archive then runs the self-test again. A failure at either stage blocks publication.

For existing branches, pushes that leave the application, bundled files, packaging scripts and workflow definitions unchanged skip both builds. A new release branch or unavailable comparison base triggers a build after tests pass. Other branches run the test workflow directly.

## Browser acceptance

With Google Chrome installed, run `python -m pip install playwright==1.51.0` after packaging. Then run `python packaging/check_editor.py macOS-arm64` or `python packaging/check_editor.py Windows-x64` from the repository root. CI performs this step before uploading archives.

The first run uses `--no-browser` and verifies sample import, OL002, plan switching, declaration selection and return navigation in Chrome. The second starts without flags. Before automated Chrome navigates, the default browser must complete an authenticated request within 40 seconds. This checks automatic startup without asserting window focus. Chrome then checks the fresh session. Keep the printed session link private.

## Local builds

Run one of these commands on the corresponding host.

- Apple silicon macOS — `python packaging/build.py macOS-arm64`
- Windows x64 — `python packaging/build.py Windows-x64`

The build extracts the generated ZIP into a temporary directory, starts the packaged program with `--self-test` and checks XLSX support, the bundled HTML, sample metadata and OL002. The archive is unsigned. Output bytes can vary between builds.

Compare the downloaded file with the published SHA256SUMS.txt using `shasum -a 256 <archive>` on macOS or `Get-FileHash <archive> -Algorithm SHA256` in PowerShell.

To regenerate screenshots, install Chrome and `playwright==1.51.0` in a separate environment and run `python -m tools.screenshots`. Only the synthetic sample catalog is used.


Archive names include VERSION. Push builds never publish. To publish, review the changelog, set VERSION to a stable X.Y.Z and update the heading in RELEASE.md to `# OraLens X.Y.Z` with matching notes. After checks pass, run Package OraLens manually on main with the same version. Both packaged self-tests must pass. Development versions are rejected by the publish step.

## Release checks and publication

Use VERSION as the product version. Update current download instructions, badges,
both landing pages, VS Code metadata, ROADMAP.md, RELEASE.md and the first
versioned CHANGELOG.md section together. Keep historical release notes intact.

Run from the root with Python 3.9+ and Node 22.

    python3 -m unittest core.test_release_docs -v
    python3 -m unittest discover -s core
    python3 -m unittest test_desktop
    python3 tools/compare_engines.py

For a rehearsal, run Package OraLens and Publish OraLens CLI from Actions on
main with Publish unchecked. Leave the optional version blank. Inspect the
archives, VSIX, wheel and source distribution in the respective runs.
A rehearsal does not exercise the final upload or environment approval.

For a stable release, review the commit and all checks first. Changing
.github/release-version on main starts a GitHub release. Changing
cli/publish-version on main independently requests PyPI publication.
Each marker must match VERSION at publication time. Leave the markers
untouched during development. For a manual GitHub release, enable Publish
and enter the exact stable version. A manual PyPI publish requires Publish
and a matching CLI marker. Avoid triggering the same release twice.

Before approving PyPI, verify main, the commit, the version and the package
artifacts in the run. Use Review deployments, choose pypi and select
Approve and deploy. Reject unexpected requests. After publication check
the tag, SHA256SUMS.txt and a clean install of the published CLI.


## Editing the offline web interfaces

Edit JavaScript in `web/`, and markup and styles in their respective HTML
files. The browser review entry point is assembled from review-engine,
review-features and review-ui in that order. Desktop is assembled from
desktop.js. Run these commands from the repository root before committing.

    python3 tools/bundle_web.py
    python3 tools/bundle_web.py --check
    python3 tools/check_web_regressions.py
    node tools/test_error_diagnostics.cjs
    node tools/test_diagnostic_evidence.cjs

Commit changed source files and their generated HTML together. The build
updates the browser Content Security Policy script digest. The generated
pages continue to work without a network or JavaScript package installer.
