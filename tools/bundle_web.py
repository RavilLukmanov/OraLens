"""Rebuild standalone HTML from its JavaScript sources, preserving offline use."""
import argparse
import base64
import hashlib
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PAGES = {
    'docs/review.html': ('sql-tokenizer', 'review-engine', 'error-diagnostics', 'diagnostic-evidence', 'review-features', 'review-ui'),
    'desktop.html': ('sql-tokenizer', 'review-engine', 'error-diagnostics', 'diagnostic-evidence', 'desktop',),
}


def render(page, modules):
    html = (ROOT / page).read_text(encoding='utf-8')
    prefix, remainder = html.split('<script>\n', 1)
    _, suffix = remainder.rsplit('</script>', 1)
    script = '\n' + ''.join((ROOT / 'web' / (name + '.js')).read_text(encoding='utf-8')
                             for name in modules)
    if re.search(r'</script', script, re.I):
        raise ValueError(f'{page}: escape closing script tags in JavaScript')
    if page == 'docs/review.html':
        digest = base64.b64encode(hashlib.sha256(script.encode('utf-8')).digest()).decode('ascii')
        prefix, changed = re.subn(r"sha256-[A-Za-z0-9+/=]+", 'sha256-' + digest, prefix)
        if changed != 1:
            raise ValueError('Expected exactly one review CSP script hash')
    return prefix + '<script>' + script + '</script>' + suffix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='fail if bundled HTML is stale')
    args = parser.parse_args()
    stale = []
    for page, modules in PAGES.items():
        path = ROOT / page
        result = render(page, modules)
        if path.read_text(encoding='utf-8') != result:
            stale.append(page)
            if not args.check:
                path.write_bytes(result.encode('utf-8'))
    if stale:
        print(('Stale: ' if args.check else 'Updated: ') + ', '.join(stale))
    else:
        print('Offline bundles and CSP hash match sources')
    return int(args.check and bool(stale))


if __name__ == '__main__':
    sys.exit(main())
