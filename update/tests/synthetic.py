#!/usr/bin/env python3
"""synthetic.py TREE NEW: a made-up later release from an unpacked layer, with everything that the real pairs of images do not have yet:
a release number, a file that is gone, a changed xfconf default and skel file, a package built again under the same version, a new package with a service,
a new system user, a diversion that comes and an alternative. For tests only."""
import glob, hashlib, os, subprocess, sys
src, dst = sys.argv[1:3]; subprocess.run(['cp', '-a', '--reflink=auto', src, dst], check=True); extra = []
P = lambda p: dst + p
def put(p, b, m=0o644, link=False):
    os.makedirs(os.path.dirname(P(p)), exist_ok=True)
    if os.path.lexists(P(p)): os.unlink(P(p))
    if link: os.symlink(b, P(p)); extra.append('lrwxrwxrwx 0/0 %d 2026-12-24 00:00 squashfs-root%s -> %s' % (len(b), p, b)); return
    open(P(p), 'wb').write(b); os.chmod(P(p), m); extra.append('-%s 0/0 %d 2026-12-24 00:00 squashfs-root%s' % ({0o644: 'rw-r--r--', 0o755: 'rwxr-xr-x'}[m], len(b), p))
def sub(p, a, b, enc='utf-8'):
    t = open(P(p)).read(); assert a in t, (p, a); open(P(p), 'w').write(t.replace(a, b, 1))
put('/usr/share/paneless/release', b'RELEASE=4\nNAME=Update Rollup 3\nBUILT=2026-12-24\n')
gone = ['/usr/share/paneless/grub/themes/ntldr/3840x2160/boot.txt', '/usr/local/lib/paneless/deskmenu/__pycache__']
for g in gone: subprocess.run(['rm', '-r', P(g)], check=True)
q = '/etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml'
sub(q, 'name="sort-order" type="uint" value="4"', 'name="sort-order" type="uint" value="0"'); sub(q, 'name="size" type="uint" value="27"', 'name="size" type="uint" value="30"')
put('/etc/skel/.w2ksyn', b'new default\n')
# built again, same version
D = '/var/lib/dpkg/info/'; f = '/usr/share/marco/../doc/x'
l = open(P(D + 'marco-common.md5sums')).read().splitlines(); h, n = next(x for x in l if x.split()[1].endswith('.xml')).split('  '); open(P('/' + n), 'ab').write(b'<!-- built again -->\n')
open(P(D + 'marco-common.md5sums'), 'w').write('\n'.join(('%s  %s' % (hashlib.md5(open(P('/' + n), 'rb').read()).hexdigest(), n)) if x.endswith(n) else x for x in l) + '\n'); print('rebuilt:', n)
# new package
X = {'/usr/lib/w2ksyn/run': (b'#!/bin/sh\nexit 0\n', 0o755), '/usr/lib/systemd/system/w2ksyn.service': (b'[Unit]\nDescription=W2KSYN\n[Service]\nType=oneshot\nRemainAfterExit=yes\nUser=w2ksyn\nExecStart=/usr/lib/w2ksyn/run\n[Install]\nWantedBy=multi-user.target\n', 0o644)}
for p, (b, m) in X.items(): put(p, b, m)
put(D + 'w2ksyn.list', '\n'.join(['/.', '/usr', '/usr/lib', '/usr/lib/w2ksyn', '/usr/lib/systemd', '/usr/lib/systemd/system', *X]).encode() + b'\n'); put(D + 'w2ksyn.md5sums', ''.join('%s  %s\n' % (hashlib.md5(b).hexdigest(), p[1:]) for p, (b, m) in X.items()).encode())
open(P('/var/lib/dpkg/status'), 'a').write('\nPackage: w2ksyn\nStatus: install ok installed\nPriority: optional\nSection: misc\nInstalled-Size: 1\nMaintainer: Test <root@localhost>\nArchitecture: all\nVersion: 1.0\nDescription: test package\n')
put('/etc/systemd/system/multi-user.target.wants/w2ksyn.service', '/usr/lib/systemd/system/w2ksyn.service', link=True)
open(P('/etc/passwd'), 'a').write('w2ksyn:x:970:970::/nonexistent:/usr/sbin/nologin\n'); open(P('/etc/group'), 'a').write('w2ksyn:x:970:\n')
# a diversion that comes, and an alternative
open(P('/var/lib/dpkg/diversions'), 'a').write('/usr/bin/tree\n/usr/bin/tree.distrib\n:\n'); put('/usr/bin/tree', b'#!/bin/sh\nexec tree.distrib "$@"\n', 0o755)
put('/var/lib/dpkg/alternatives/w2kalt', b'auto\n/usr/bin/w2kalt\n\n/usr/lib/w2ksyn/run\n10\n\n'); put('/usr/bin/w2kalt', '/etc/alternatives/w2kalt', link=True); os.symlink('/usr/lib/w2ksyn/run', P('/etc/alternatives/w2kalt'))
out = []
for line in open(src + '.lls', errors='surrogateescape'):
    q = line.rstrip('\n').partition('squashfs-root')[2].split(' -> ')[0]
    if any(q == g or q.startswith(g + '/') for g in gone) or any(e.partition('squashfs-root')[2].split(' -> ')[0] == q for e in extra): continue
    out.append(line)
open(dst + '.lls', 'w', errors='surrogateescape').write(''.join(out) + '\n'.join(extra) + '\n')
