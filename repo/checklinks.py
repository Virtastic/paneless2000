#!/usr/bin/python3 -I
"""checklinks.py CLONE: every relative link of README.md, NOTICE.md and docs/*.md leads to a file and heading that exist."""
import os, re, sys
top = os.path.realpath(sys.argv[1]); bad = 0
def anchors(p):
    t = open(p, encoding='utf-8').read(); a = set(re.findall(r'<a (?:id|name)="([^"]+)"', t))
    for h in re.findall(r'^#+ (.+)$', t, re.M):
        h = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', h).lower(); a.add(re.sub(r'[^\w\- ]', '', h).strip().replace(' ', '-'))
    return a
pages = [os.path.join(top, n) for n in ('README.md', 'NOTICE.md', '.github/CONTRIBUTING.md', '.github/SECURITY.md')] + [os.path.join(top, 'docs', n) for n in sorted(os.listdir(top + '/docs')) if n.endswith('.md')]
for p in pages:
    t = re.sub(r'```.*?```', '', open(p, encoding='utf-8').read(), flags=re.S)
    for l in re.findall(r'\]\(([^)\s]+)\)', t) + re.findall(r'(?:src|href)="([^"]+)"', t):
        if re.match(r'https?:|mailto:', l): continue
        f, _, frag = l.partition('#'); q = os.path.normpath(os.path.join(os.path.dirname(p), f)) if f else p
        if not os.path.exists(q) or frag and frag not in anchors(q): print('dead link:', os.path.relpath(p, top), l); bad += 1
print('%d pages, %d dead links' % (len(pages), bad)); sys.exit(bool(bad))
