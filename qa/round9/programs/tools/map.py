#!/usr/bin/env python3
"""map.py: writes ../MAP.tsv from the blocks below. Line: function | where | source | behind it | state | proof | note"""
import os
A = 'proven in appsreal/REALITY.md'
R7 = 'proven in qa/round7/scan-programs/REPORT.md'
R7A = 'proven in qa/round7/apps/REPORT.md'
AN = 'proven in appsnew/INTEGRATION.md (test script)'
H = 'r9 harness'
B = []


def area(name, text):
    for l in text.strip().split('\n'):
        c = [x.strip() for x in l.split('|')]
        assert len(c) == 7, l
        c[5] = {'A': A, 'R7': R7, 'R7A': R7A, 'AN': AN, 'H': H}.get(c[5].split(':')[0], c[5].split(':')[0]) + (': ' + c[5].split(':', 1)[1].strip() if ':' in c[5] and c[5].split(':')[0] in ('A', 'R7', 'R7A', 'AN', 'H') else c[5][len(c[5].split(':')[0]):])
        assert c[4] in ('works', 'partial', 'missing', 'greyed', 'impossible', 'n/a', 'untested'), l
        B.append('\t'.join([name] + c))


exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'map-rows.py'), encoding='utf-8').read())
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../MAP.tsv'), 'w', encoding='utf-8').write('\n'.join(B) + '\n')
n = {}
for l in B:
    k = l.split('\t')
    n[(k[0], k[5])] = n.get((k[0], k[5]), 0) + 1
print(len(B), n)
