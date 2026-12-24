"""Parse helpdeco output (.hpj [MAP] + .rtf topics) into {map_number: popup_text}, {context_name: text}."""
import re


# Symbol-font code points used in Win2K help text -> Unicode
SYMBOL = {0xe4: '\u2122', 0xd4: '\u2122', 0xd2: '\u00ae', 0xe2: '\u00ae', 0xd3: '\u00a9', 0xe3: '\u00a9',
          0xb7: '\u2022', 0xae: '\u2192', 0xac: '\u2190', 0xb4: '\u00d7', 0xb1: '\u00b1', 0xb3: '\u2265',
          0xa3: '\u2264', 0xb9: '\u2260', 0xbb: '\u2248', 0xa5: '\u221e', 0xb0: '\u00b0'}
IMG = '\ufffc'   # inline {bmc file.bmp} bitmap (the "?" button etc.)


def _rtf_to_text(s, symfonts=()):
    """-> (text, [inline bitmap names])"""
    imgs = []
    s = re.sub(r'\\\{bm[clr]t? ([^\\}]+)\\\}', lambda m: (imgs.append(m.group(1).strip()), '\\uc0 \\u65532 ')[1], s)
    font, fstack = 0, []
    out = []
    i = 0
    depth_skip = []
    depth = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == '{':
            depth += 1
            fstack.append(font)
            # skip footnotes / destinations
            m = re.match(r'\{(\\\*)?\\(footnote|fonttbl|colortbl|stylesheet|info|pict)', s[i:])
            m2 = re.match(r'\{\\up [#$K+!@>*]\}', s[i:])
            if m or m2:
                d = 0
                while i < n:
                    if s[i] == '\\':
                        i += 2; continue
                    if s[i] == '{':
                        d += 1
                    elif s[i] == '}':
                        d -= 1
                        if d == 0:
                            break
                    i += 1
                depth -= 1
            i += 1
            continue
        if ch == '}':
            depth -= 1; i += 1
            font = fstack.pop() if fstack else 0
            continue
        if ch == '\\':
            m = re.match(r"\\([a-z]+)(-?\d+)? ?", s[i:])
            if m:
                w = m.group(1)
                if w == 'f' and m.group(2):
                    font = int(m.group(2))
                elif w == 'plain':
                    font = 0
                elif w == 'u' and m.group(2):
                    out.append(chr(int(m.group(2)) & 0xffff))
                elif w in ('par', 'line'):
                    out.append('\n')
                elif w == 'tab':
                    out.append('\t')
                elif w in ('emdash',):
                    out.append('\u2014')
                elif w in ('endash',):
                    out.append('\u2013')
                elif w == 'bullet':
                    out.append('\u2022')
                elif w in ('lquote', 'rquote'):
                    out.append("'")
                elif w in ('ldblquote', 'rdblquote'):
                    out.append('"')
                i += m.end(); continue
            m = re.match(r"\\'([0-9a-fA-F]{2})", s[i:])
            if m:
                v = int(m.group(1), 16)
                out.append(SYMBOL.get(v, '?') if font in symfonts else bytes([v]).decode('cp1252', 'replace'))
                i += 4; continue
            if i + 1 < n:
                c2 = s[i + 1]
                if c2 in '\\{}':
                    out.append(c2)
                elif c2 == '~':
                    out.append('\u00a0')
                elif c2 == '-':
                    pass
                elif c2 == '\n':
                    out.append('\n')
                i += 2; continue
        if ch in '\r\n':
            i += 1; continue
        out.append(ch); i += 1
    t = ''.join(out)
    t = re.sub(r'[ \t]+\n', '\n', t)
    t = re.sub(r'\n{3,}', '\n\n', t)
    return '\n'.join(l.strip() for l in t.strip().split('\n')), imgs


def load(hpj, rtf):
    names = {}
    sec = None
    for line in open(hpj, encoding='cp1252', errors='replace'):
        line = line.strip()
        if line.startswith('['):
            sec = line; continue
        if sec == '[MAP]' and line:
            p = line.split()
            if len(p) >= 2:
                try:
                    names.setdefault(int(p[1], 0), p[0])
                except ValueError:
                    pass
    data = open(rtf, encoding='latin-1').read()
    ft = re.search(r'\{\\fonttbl(.*?)\}\}', data)
    symfonts = {int(n) for n, name in re.findall(r'\{\\f(\d+)\\f\w+ ([^;]+);\}', ft.group(1) if ft else '')
                if 'symbol' in name.lower()}
    topics = {}
    for chunk in re.split(r'\\page\b', data):
        ctx = re.findall(r'\{\\footnote\\pard\\plain\{\\up #\} ([^}]+)\}', chunk)
        if not ctx:
            continue
        txt = _rtf_to_text(chunk, symfonts)
        for c in ctx:
            topics[c.strip()] = txt
    bynum = {}
    for num, name in names.items():
        if name in topics:
            bynum[num] = (name, topics[name])
    return names, topics, bynum
