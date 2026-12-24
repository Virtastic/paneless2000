#!/usr/bin/env python3
"""mkstr.py FILE > strings.txt : the string table of a CD file in the form that w2kdlg.strings() reads"""
import sys, os, struct
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../round10/look/tools'))
import dlgs
for i, m in sorted(dlgs.res(open(sys.argv[1], 'rb').read(), 6)):
    p = 0
    for k in range(16):
        if p + 2 > len(m): break
        n = struct.unpack_from('<H', m, p)[0]
        t = m[p + 2:p + 2 + n * 2].decode('utf-16le'); p += 2 + n * 2
        if t: print('%5d %s' % ((int(i) - 1) * 16 + k, t.replace('\\', '\\\\').replace('\r', '\\r').replace('\n', '\\n').replace('\t', '\\t')))
