"""Underlined letters of the admin windows against the CD's own files. letters.py reads whole DLLs with `strings`; snap-ins keep their menu words
in string tables with a description behind a line break, which it misses. Usage: letters-admin.py FOLDER (7z x FILE.dll of each file: .rsrc/)."""
import sys, re, glob, collections, os, subprocess
orig = collections.defaultdict(set)
for f in glob.glob(sys.argv[1] + '/r-*/.rsrc/**/*', recursive=True):
    if os.path.isdir(f):
        continue
    n = f.split('/r-')[1].split('/')[0]
    b = open(f, 'rb').read()
    t = b.decode('utf-16-le', 'replace') if f.endswith('.txt') else '\n'.join(m.group(0).decode('utf-16-le') for m in re.finditer(rb'(?:[\x20-\x7e]\x00){3,}', b))
    for l in re.split(r'[\n\r\t]|\\n|\\t|\\r', t):
        l = re.sub(r'^\d+\s', '', l).strip()
        if '&' in l and len(l) < 70:
            orig[re.sub(r'\.\.\.$', '', l.replace('&', '')).strip().lower()].add((l, n))
for f in sorted(p for d in ('admintools', 'systools', 'toolsreal', 'security', 'cplreal') for p in glob.glob(d + '/rootfs/**/*.py', recursive=True)):
    seen = set()
    for i, line in enumerate(open(f, errors='replace'), 1):
        for m in re.finditer(r"'([^'\n]{3,60})'|\"([^\"\n]{3,60})\"", line):
            s = m.group(1) or m.group(2)
            k = re.sub(r'\.\.\.$', '', s.replace('_', '')).strip().lower()
            if k not in orig or s in seen or ' ' not in s and '_' not in s:
                continue
            seen.add(s)
            o = orig[k]
            if '_' in s and not any(x.replace('&', '_').rstrip('.').lower() == s.rstrip('.').lower() for x, _ in o):
                print('%-22s %4d  ours %-34s real %s' % (os.path.basename(f), i, s, ' | '.join('%s (%s)' % x for x in sorted(o))[:120]))
