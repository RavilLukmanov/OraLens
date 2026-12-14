"""Offline Oracle SQL review. This prototype scans tokens, not a full grammar."""
import argparse
import re
from pathlib import Path
from typing import NamedTuple


class Finding(NamedTuple):
    code: str
    line: int
    column: int
    message: str


TOKEN = re.compile(
    r"""--[^\r\n]*|/\*.*?(?:\*/|\Z)|n?q'(?P<delimiter>\S)|"""
    r"""'(?:''|[^'])*(?:'|\Z)|"(?:""|[^"])*(?:"|\Z)|"""
    r""":[\w$#]+|[\w$#]+|[();,]""", re.I | re.S)
STOP = set("GROUP ORDER HAVING UNION INTERSECT MINUS FETCH OFFSET CONNECT START MODEL QUALIFY FOR RETURNING".split())


def tokens(sql):
    pos = 0
    while True:
        m = TOKEN.search(sql, pos)
        if not m:
            return
        pos = m.end()
        d = m['delimiter']
        if d:
            end = sql.find(dict(zip('[({<', '])}>')).get(d, d) + "'", pos)
            if end < 0:
                return
            pos = end + 2
        else:
            yield m[0].upper(), m.start()


def analyze(sql: str):
    """Report one warning per mixed WHERE group, with one-based positions."""
    findings = []
    # Each parenthesis level tracks WHERE scope, first operator and BETWEEN.
    stack = []
    active, first, between = False, None, False
    case_depth = 0
    for word, offset in tokens(sql):
        if word == ';':
            stack.clear()
            active, first, between, case_depth = False, None, False, 0
        elif word == 'CASE':
            case_depth += 1
        elif case_depth:
            case_depth -= int(word == 'END')
        elif word == '(':
            stack.append((active, first, between))
            first, between = None, False
        elif word == ')' and stack:
            active, first, between = stack.pop()
        elif word == 'WHERE' or word == 'SELECT' or word in STOP:
            active, first, between = word == 'WHERE', None, False
        elif active and word == 'BETWEEN':
            between = True
        elif active and word == 'AND' and between:
            between = False
        elif active and word in ('AND', 'OR'):
            if first is None:
                first = word
            elif first != word and first != 'reported':
                findings.append(Finding(
                    'OL001', sql.count('\n', 0, offset) + 1,
                    offset - sql.rfind('\n', 0, offset),
                    'AND binds more tightly than OR. Check which filters '
                    'apply to each branch and group them explicitly.'))
                first = 'reported'
    return findings


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    args = parser.parse_args()
    try:
        results = analyze(args.file.read_text(encoding='utf-8-sig'))
    except (OSError, UnicodeError) as error:
        parser.error(str(error))
    for item in results:
        print(f'{item.line}:{item.column} {item.code} {item.message}')
    if not results:
        print('No OL001 warnings. SQL validity was not checked.')
