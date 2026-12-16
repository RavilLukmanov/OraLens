"""Offset-preserving Oracle lexical primitives for raw and masked text."""
import re

# Skip directly to protected spans when building the two Source views.
PROTECTED = re.compile(
    r"""(?P<comment>--[^\r\n]*|/\*.*?(?:\*/|\Z))|"""
    r"""(?<![\w$#])n?q'(?P<delimiter>\S)|"""
    r"""(?P<quoted>(?<![\w$#])n'(?:''|[^'])*(?:'|\Z)|"""
    r"""'(?:''|[^'])*(?:'|\Z)|"(?:""|[^"])*(?:"|\Z))""", re.I | re.S)
PAIRS = dict(zip('[({<', '])}>'))
WORD = r':[\w$#]+|[\w$#]+'
STRUCTURE = re.compile(WORD + r'|[();,]')
SCOPE = re.compile(WORD + r'|[()]')
MASKED = re.compile(WORD + r'|<>|!=|<=|>=|:=|=>|\|\||\?+|\S')
PLAIN = re.compile(r'(?P<bind>:[\w$#]+)|(?P<word>[\w$#]+)|(?P<symbol>\S)')


def protected(sql):
    """Emit kind and half-open offsets. Mask unfinished spans through EOF."""
    pos = 0
    while True:
        match = PROTECTED.search(sql, pos)
        if not match:
            return
        pos = match.end()
        if match.lastgroup == 'delimiter':
            d = match['delimiter']
            end = sql.find(PAIRS.get(d, d) + "'", pos)
            pos = len(sql) if end < 0 else end + 2
        yield match.lastgroup, match.start(), pos


def layout_tokens(sql):
    """Formatter mode retains comments and single-symbol operator boundaries."""
    start = 0
    for kind, a, b in protected(sql):
        yield from plain_tokens(sql, start, a)
        text = sql[a:b]
        if kind == 'delimiter':
            raise ValueError('Alternative quoting is not supported in this preview.')
        if kind == 'comment':
            if text.startswith('/*') and (len(text) < 4 or not text.endswith('*/')):
                raise ValueError('Unclosed quote or comment.')
        else:
            quote = '"' if text.startswith('"') else "'"
            if not text.endswith(quote) or text.count(quote) % 2:
                raise ValueError('Unclosed quote or comment.')
        yield text, a, b, kind
        start = b
    yield from plain_tokens(sql, start, len(sql))


def plain_tokens(sql, start, end):
    for match in PLAIN.finditer(sql, start, end):
        key = match[0].upper() if match.lastgroup == 'word' else match[0]
        yield key, match.start(), match.end(), match.lastgroup
