#!/usr/bin/python3 -I
"""recount.py: the feature map of today -> qa/map/MAP.tsv and docs/features.md, prints the counts and what is open.
round 9 and 10 (qa/round10/MAP.tsv) + round 11's rows + later.tsv + round 20's tables (function, state, proof: add a line to later.tsv
whenever a function is finished; one that round 20 has a line for is changed in its TABLE.tsv)."""
import collections, csv, glob, os, sys
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
MERGED = ('21/office', '22/domain', '23/servicepack', '22/netmeeting', '22/vpn', '22/telephony', '21/consoles2', '22/offline', '22/power', '22/files', '21/cmdline', '21/consoles', '22/logon', '22/input', '24/shell', '24/word', '24/consoles', '24/ppt-format', '24/controls', '24/excel-cells', '24/office-shared', '24/ppt-show', '24/print-preview', '24/clipart-help', '24/excel-boxes', '26/boot', '26/cmd', '26/explorer', '26/browser', '26/browser2', '26/print', '26/consoles', '26/policy', '26/dosbox2', '26/access', '26/dosbox', '27/services', '27/browser', '27/apps', '28/apps', '28/web', '28/office')           # parts of rounds 21 to 26 whose files are in the project: add one when it is merged
STATES = {'works', 'partial', 'greyed', 'missing', 'n/a', 'untested', 'impossible'}
read = lambda p: [r for r in csv.reader(open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE) if r]
rows = [r for r in read('round10/MAP.tsv') if len(r) > 6 and r[6].strip() in STATES]
key = lambda s: s.strip().lower()
at = collections.defaultdict(list)
for i, r in enumerate(rows): at[key(r[2])].append(i)
new = 0
for p in sorted(glob.glob('round11/*/MAP.tsv')):
    for r in read(p):
        n = next((i for i, c in enumerate(r) if c.strip() in STATES), None)          # the three agents wrote different numbers of columns
        if n is None: continue
        name = r[1] if r[0] == r[1] or len(r) > 7 and n > 5 else r[1] if n < 6 else r[2]
        for cand in r[:4]:
            if key(cand) in at: name = cand; break
        else:
            name = r[2] if n > 5 else r[1]
        full = [r[0], r[0], name] + (r[n - 3:n] if n >= 3 else ['', '', '']) + r[n:]
        full = (full + [''] * 9)[:9]
        if key(name) in at:
            for i in at[key(name)]: rows[i] = rows[i][:3] + full[3:]
        else:
            at[key(name)].append(len(rows)); rows.append(full); new += 1
gone = set()
for r in read('map/later.tsv') + [r for p in sorted(glob.glob('round20/*/TABLE.tsv')) + [next(p for p in ('round%s/MAP-ROWS.tsv' % m, 'round%s/TABLE.tsv' % m) if os.path.exists(p)) for m in MERGED] if 'officemenus' not in p for r in read(p)[1:]]:
    if r[0].startswith('+'):                                                            # a function that no earlier list had: "+area: name"
        k, name = r[0][1:].split(': ', 1); r = [name] + r[1:]
        if key(name) not in at: at[key(name)].append(len(rows)); rows.append([k, k, name, '', '', '', '', '', ''])
    if key(r[0]) not in at: sys.exit('later.tsv or rounds 20 to 24: no such function: ' + r[0])
    if r[1] == 'drop': gone.update(at[key(r[0])]); continue                              # another row says the same, better
    if r[1] not in STATES: sys.exit('later.tsv or rounds 20 to 24: no such state: ' + r[1])
    for i in at[key(r[0])]:
        x = (rows[i] + [''] * 9)[:9]; x[6], x[7], x[8] = r[1], r[2] if len(r) > 2 else '', ''; rows[i] = x
rows = [r for i, r in enumerate(rows) if i not in gone]
with open('map/MAP.tsv', 'w', encoding='utf-8') as f:
    f.writelines('\t'.join(r) + '\n' for r in rows)
c = collections.Counter(r[6].strip() for r in rows)

# ------------------------------------------------------------ docs/features.md
AREAS = [('controlpanel', 'Control Panel'), ('consoles', 'Administrative Tools'), ('shellnet', 'Explorer, network and sharing'),
         ('programs', 'Programs and accessories'), ('cmdline', 'Command Prompt')]
SAY = {'works': 'yes', 'partial': 'partly', 'greyed': 'greyed out', 'missing': 'no', 'untested': 'not tested', 'impossible': 'not possible'}
cell = lambda s: '' if s.strip() in ('-', '') else s.strip().replace('|', '\\|').replace('<', '&lt;').replace('*', '\\*').replace('_', '\\_')
out = open('map/features-top.md', encoding='utf-8').read()
total = lambda rs: collections.Counter(r[6].strip() for r in rs)
shown = [r for r in rows if r[6].strip() != 'n/a']
part = lambda r, k: r[0] == k or k == 'controlpanel' and r[0] == 'system'
heads = ['works', 'partial', 'greyed', 'untested', 'missing', 'impossible']
out += '\n## In numbers\n\n| Area | Works | Partly | Greyed out | Not tested | Missing | Not possible |\n|---|---|---|---|---|---|---|\n'
for k, name in AREAS:
    n = total(r for r in shown if part(r, k)); out += '| [%s](#%s) | %s |\n' % (name, k, ' | '.join(str(n[h]) for h in heads))
n = total(shown); out += '| **All** | %s |\n' % ' | '.join('**%d**' % n[h] for h in heads)
for k, name in AREAS:
    rs = [r for r in shown if part(r, k)]
    out += '\n<a id="%s"></a>\n\n## %s\n\n<details>\n<summary><b>%d functions</b></summary>\n\n| Function | Where | What does the job | Works |\n|---|---|---|---|\n' % (k, name, len(rs))
    out += ''.join('| %s | %s | %s | %s |\n' % (cell(r[2]), cell(r[3]) if r[3].strip() not in ('none', 'same') else '', cell(r[5]) if r[5].strip() not in ('none', 'nothing', 'same') else '', SAY[r[6].strip()]) for r in rs)
    out += '\n</details>\n'
open('../docs/features.md', 'w', encoding='utf-8').write(out + '\n---\n\n[All pages](README.md)\n')
print(len(rows), dict(c))
if len(sys.argv) > 1:
    for r in rows:
        if r[6].strip() in sys.argv[1:]: print(r[6], '|', r[0][:7], '|', r[2][:90], '|', r[-1][:120] or r[7][:120])
