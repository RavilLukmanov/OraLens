"""Offline publication checks. Do not compare historical releases or trigger markers."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
REPO = 'https://github.com/RavilLukmanov/OraLens'
VERSION = re.compile(r'(?<![\d.])\d+\.\d+\.\d+(?:-(?:rc|beta|alpha)\.?\d+)?')
CURRENT = {
    'README.md': 3, 'DESKTOP.md': 1, 'CANDIDATE.md': 4, 'ROADMAP.md': 1,
    'assets/badges.svg': 2, 'docs/index.html': 1, 'docs/ru.html': 1,
    'vscode/README.md': 1, 'RELEASE.md': 5,
}


def check_docs(files, version):
    errors = []
    for path, minimum in CURRENT.items():
        body = files[path]
        # Only the download section is current in the desktop walkthrough.
        if path == 'DESKTOP.md':
            body = body.split('\n## ', 2)[1]
        if path == 'README.md':
            body = re.sub(r'^The screenshot below shows .*$', '', body, flags=re.M)
        if path == 'RELEASE.md':
            body = re.sub(r'^## What changed since .*$', '', body, flags=re.M)
        found = VERSION.findall(body)
        if len(found) < minimum or set(found) != {version}:
            errors.append(f'{path} expected {version}, found {found}')
    if json.loads(files['vscode/package.json'])['version'] != version:
        errors.append('vscode/package.json version mismatch')
    latest = re.search(r'^## (\d+\.\d+\.\d+\S*)', files['CHANGELOG.md'], re.M)
    if not latest or latest[1] != version:
        errors.append('CHANGELOG.md first version mismatch')
    required = {
        'vscode/README.md': [f'({REPO}/releases/tag/v{version})'],
        'RELEASE.md': [f'# OraLens {version}\n', f'oralens-{version}.vsix',
                       f'{REPO}/tree/v{version}/vscode'],
        'README.md': ['(assets/badges.svg)', 'https://pypi.org/project/oralens/'],
    }
    for path in ('CANDIDATE.md', 'RELEASE.md'):
        required.setdefault(path, []).extend(
            f'OraLens-{version}-{platform}.zip' for platform in ('Windows-x64', 'macOS-arm64'))
    for path, targets in required.items():
        for target in targets:
            if target not in files[path]:
                errors.append(f'{path} missing {target.strip()}')
    if re.search(r'No PyPI release yet|Before the first tagged release', files['ROADMAP.md'], re.I):
        errors.append('ROADMAP.md contains obsolete release status')
    return errors


class ReleaseDocs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
        cls.files = {name: (ROOT / name).read_text(encoding='utf-8')
                     for name in [*CURRENT, 'CHANGELOG.md', 'vscode/package.json']}

    def test_release(self):
        self.assertRegex(self.version, r'^\d+\.\d+\.\d+(?:-rc\.\d+)?$')
        self.assertEqual(check_docs(self.files, self.version), [])

    def test_detect_drift(self):
        for path in self.files:
            with self.subTest(path=path):
                changed = dict(self.files)
                changed[path] = changed[path].replace(self.version, '999.999.999', 1)
                self.assertTrue(any(path in error for error in check_docs(changed, self.version)))

    def test_downloads(self):
        for path, token in [('vscode/README.md', '/releases/tag/'),
                            ('CANDIDATE.md', 'Windows-x64.zip'), ('RELEASE.md', '.vsix')]:
            with self.subTest(path=path):
                changed = dict(self.files)
                changed[path] = changed[path].replace(token, 'broken')
                self.assertTrue(any(path in error for error in check_docs(changed, self.version)))
        for path in [*ROOT.glob('*.md'), *(ROOT / 'docs').rglob('*.html'), ROOT / 'vscode/README.md']:
            self.assertNotRegex(path.read_text(encoding='utf-8'), r'downloads/[^\s)"]+\.vsix', str(path))
