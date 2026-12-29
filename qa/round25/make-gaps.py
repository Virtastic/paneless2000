#!/usr/bin/python3 -I
"""make-gaps.py: the six FINDINGS.tsv of round 25 -> GAPS.md, one readable list (verdict, then value, then effort)"""
import csv, glob, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
AREA = {'cmdpolicy': 'Command Prompt, policies, Windows programs', 'consoles': 'Administrative Tools', 'controlpanel': 'Control Panel',
        'inventory': 'Found on the CD, never listed', 'programs': 'Programs, Internet Explorer, Outlook Express, Office', 'shellnet': 'Explorer and network'}
rows = []
for p in sorted(glob.glob('*/FINDINGS.tsv')):
    for x in list(csv.reader(open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE))[1:]:
        if x: x = (x + [''] * 10)[:10]; rows.append((p.split('/')[0], x))
V = {'high': 0, 'medium': 1, 'low': 2}; E = {'S': 0, 'M': 1, 'L': 2}
first = lambda s: (s.split() or [''])[0].strip(':,;')
c = lambda s, n: (s if len(s) <= n else s[:n].rsplit(' ', 1)[0] + ' ...').replace('|', '/').replace('<', '&lt;')
out = ['# Round 25: what is still not connected, and what could be used instead', '',
       'Written by make-gaps.py from the six FINDINGS.tsv; evidence and risk are there. Some items appear in two areas.',
       'S = under a day of one helper, M = more, L = large. "hollow" = looks alive and does nothing.', '']
for verdict, title in (('build', 'To build'), ('owner', 'Needs a decision'), ('cannot', 'Not possible, or not honestly')):
    rs = [(a, x) for a, x in rows if first(x[9]).lower() == verdict]
    out += ['## %s (%d)' % (title, len(rs)), '']
    for a in AREA:
        r = sorted((x for b, x in rs if a == b), key=lambda x: (V.get(first(x[8]), 3), E.get(first(x[6]), 3)))
        if r: out += ['### %s (%d)' % (AREA[a], len(r)), '', '| Function | Today | Alternative | Effort | Value |', '|---|---|---|---|---|'] + \
            ['| %s | %s | %s | %s | %s |' % (c(x[0], 120), first(x[2]), c(x[5] if verdict != 'cannot' else x[9], 260), first(x[6]), first(x[8])) for x in r] + ['']
open('GAPS.md', 'w', encoding='utf-8').write('\n'.join(out) + '\n'); print(len(rows), 'rows')
