#!/usr/bin/python3
"""mkpatches.py ORIG TREE: one unified diff per topic into appsreal/patches, then checks each alone and all in sequence
against copies of the current tree. TREE is a changed copy of ORIG; files the tree changed meanwhile are reported."""
import difflib, os, shutil, subprocess, sys, tempfile
A = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P = os.path.dirname(A); O, T = sys.argv[1:3]
ACC = 'accessories/rootfs/usr/lib/paneless-accessories/w2k/'
TOPICS = [('00-dialog-group-boxes-take-no-clicks', ['cpl2/rootfs/usr/lib/paneless/cpl2/w2kdlg.py']),
          ('00-message-default-button-and-settings-files', [ACC + 'common.py']),
          ('01-fontdlg-without-effects', ['accessories2/rootfs/usr/lib/paneless-accessories/w2k/fontdlg.py']),
          ('02-notepad', ['apps/rootfs/usr/local/bin/paneless-notepad']),
          ('03-wordpad-rtf', ['apps2/rootfs/usr/lib/paneless-wordpad/w2kwordpad/rtf.py']),
          ('04-wordpad', ['apps2/rootfs/usr/lib/paneless-wordpad/w2kwordpad/wordpad.py', 'apps2/rootfs/usr/lib/paneless-wordpad/w2kwordpad/dlu.py']),
          ('05-paint', [ACC + 'mspaint.py']), ('06-magnifier', ['systools/rootfs/usr/lib/paneless-systools/magnify.py'])]
extra = os.path.join(A, 'tools', 'topics.txt')
if os.path.exists(extra):
    TOPICS += [(l.split()[0], l.split()[1:]) for l in open(extra) if l.strip()]
for f in os.listdir(A + '/patches'):
    os.unlink(A + '/patches/' + f)
seq = tempfile.mkdtemp(); made = []
for name, files in TOPICS:
    out = []
    for f in files:
        if not os.path.exists(T + '/' + f):
            continue
        if open(O + '/' + f).read() != open(P + '/' + f).read():
            print('CHANGED IN THE TREE SINCE THE COPY:', f)
        out += difflib.unified_diff(open(O + '/' + f).read().splitlines(True), open(T + '/' + f).read().splitlines(True), 'a/' + f, 'b/' + f, n=3)
        os.makedirs(os.path.dirname(seq + '/' + f), exist_ok=True)
        if not os.path.exists(seq + '/' + f):
            shutil.copy2(P + '/' + f, seq + '/' + f)
    if out:
        open(A + '/patches/%s.patch' % name, 'w').write(''.join(out)); made.append(name)
for n in made:
    f = A + '/patches/%s.patch' % n
    a = subprocess.run(['patch', '-p1', '--dry-run', '-s', '-d', P, '-i', f], capture_output=True, text=True)
    b = subprocess.run(['patch', '-p1', '-s', '-d', seq, '-i', f], capture_output=True, text=True)
    print(n, 'alone', 'OK' if a.returncode == 0 else a.stdout, '| in sequence', 'OK' if b.returncode == 0 else b.stdout, '|', sum(1 for _ in open(f)), 'lines')
shutil.rmtree(seq)
