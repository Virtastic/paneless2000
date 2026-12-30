#!/usr/bin/python3
"""Two parts must not give their boxes the same name: boxes.py keeps one table of names, and the later one silently wins.
In the project folder, no machine needed: python3 -I office/tests/names.py"""
import ast
import glob
import os
import sys

here = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'rootfs/usr/lib')
where, asked = {}, {}
for f in glob.glob(here + '/paneless/office-options/*.py'):
    if os.path.basename(f) in ('xlboxes.py', 'xlcharts.py', 'xlformat.py', 'xladd.py'):
        continue                                # they register as "Excel.NAME"
    for n in ast.parse(open(f, encoding='utf-8').read()).body:
        if isinstance(n, ast.ClassDef):
            where.setdefault(n.name, []).append(os.path.basename(f))
for f in glob.glob(here + '/libreoffice/share/extensions/paneless-office/pythonpath/*.py'):
    for n in ast.walk(ast.parse(open(f, encoding='utf-8').read())):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in where:
            asked.setdefault(n.value, set()).add(os.path.basename(f))
WORDS = {'Pages', 'Bar', 'Lines'}                               # plain words of Excel's headers and charts, no box is asked for
bad = [k for k in asked if len(where[k]) > 1 and k not in WORDS]
for k in bad:
    print('FAIL', k, 'is in', ' and '.join(where[k]), '- asked for by', ', '.join(sorted(asked[k])))
print('%d boxes, %d names used twice' % (len(asked), len(bad)))
sys.exit(bool(bad))
