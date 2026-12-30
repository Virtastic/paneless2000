#!/usr/bin/env python3
"""mkpatches.py : patches/ from rootfs/ (kept by module) against the project tree; new text files as whole files, the rest in BINARIES.txt"""
import subprocess, os, shutil
os.chdir(os.path.dirname(os.path.abspath(__file__)) + '/..')
T = [('00-freeze-on-minimize', ['animations/rootfs', 'animations/tools']), ('01-marco-paneless11', ['animations/marco', 'build.sh']), ('02-greyed-maximize-artwork', ['fidelity4']), ('03-command-prompt', ['cmd/']),
     ('04-sound-recorder', ['accessories/rootfs/usr/lib/paneless-accessories/w2k/sndrec32.py']), ('05-internet-explorer', ['logon-browser', 'rootfs/usr/share/paneless/ie5', 'oesweep/']),
     ('06-help', ['everyday']), ('07-search-bar', ['shell2', 'explorer/rootfs/usr/lib/paneless-explorer/search']), ('08-explorer-folders', ['explorer', 'apps/']),
     ('09-small-ones', ['apps2', 'accessories']), ('10-xfdesktop-paneless2', ['dragicons'])]
root = os.path.abspath('../../..'); shutil.rmtree('patches', ignore_errors=True); os.makedirs('patches')
files = sorted(os.path.relpath(os.path.join(d, f), 'rootfs') for d, _, fs in os.walk('rootfs') for f in fs); used = set()
def istext(p):
    try: return '\0' not in open(p, encoding='utf-8').read()
    except UnicodeDecodeError: return False
for n, pre in T:
    out = ''
    for f in files:
        if f in used or not any(f.startswith(p) for p in pre) or not istext('rootfs/' + f) or f.endswith('SHA256SUMS'): continue
        o = root + '/' + f; used.add(f); new = not os.path.exists(o)
        r = subprocess.run(['diff', '-u', '--label', '/dev/null' if new else 'a/' + f, '--label', 'b/' + f, '/dev/null' if new else o, 'rootfs/' + f], capture_output=True, text=True).stdout
        if not r: print('unchanged', f)
        out += r
    if out: open('patches/%s.patch' % n, 'w').write(out)
B = [f for f in files if f not in used]
open('patches/BINARIES.txt', 'w').write('\n'.join(B) + '\n')
print('binaries', len(B), 'text left over', [f for f in B if istext('rootfs/' + f) and not f.endswith('SHA256SUMS')])
