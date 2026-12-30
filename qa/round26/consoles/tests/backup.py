#!/usr/bin/python3
"""Backup's engine with a System State: run in a test machine as the user, with the output of `paneless-backup-helper system-state` (made by root) as argument"""
import os, stat, sys, tarfile, tempfile
sys.path.insert(0, '/usr/lib/paneless-systools')
os.environ['XDG_DATA_HOME'] = tempfile.mkdtemp()
import ntbackup_engine as e
d = tempfile.mkdtemp()
sec = e.Secrets(open(sys.argv[1], 'rb').read())
own = os.path.join(d, 'mine'); os.mkdir(own); open(own + '/a.txt', 'w').write('x' * 100)
shut = own + '/shut'; os.mkdir(shut); open(shut + '/f', 'w').write('y'); os.chmod(shut, 0)
open(d + '/b.bkf.part', 'w').close(); os.chmod(d + '/b.bkf.part', 0o666)            # left by a power cut, readable by everybody
modes = set()
rep = e.backup(d + '/b.bkf', [own, e.STATE], [], 't', secrets=sec, progress=lambda *_: modes.add(stat.S_IMODE(os.stat(d + '/b.bkf.part').st_mode)))
assert modes == {0o600}, modes
assert stat.S_IMODE(os.stat(d + '/b.bkf').st_mode) == 0o600
assert len(rep['skipped']) == 1 and rep['skipped'][0].startswith(shut), rep['skipped']
assert '/etc/shadow' in rep['secrets']
v = e.verify(d + '/b.bkf', secrets=sec)
assert not v['different'], v['different']
rep['verify'] = v
text = open(e.write_log(rep)).read()
assert 'C:\\etc\\shadow' in text and '1 file was skipped.' in text and 'shut' in text
assert open(own + '/a.txt').read() == 'x' * 100
names = [m.name for m in tarfile.open(d + '/b.bkf', 'r:zst')]
assert len(names) == len(set(names)), 'a file twice'
r = e.restore(d + '/b.bkf', ['etc/shadow', 'etc/ssl'], d + '/out')
assert os.path.isfile(d + '/out/etc/shadow') and not r['skipped'], r['skipped'][:3]
assert os.path.islink(d + '/out/etc/ssl/certs/ISRG_Root_X1.pem')
n = e.backup(d + '/c.bkf', [e.STATE], [], 't')
assert len(n['skipped']) > 30 and not n['secrets']
print('ok:', rep['files'], 'files,', len(rep['secrets']), 'closed;', 'FAT private:', e.private(sys.argv[2]) if len(sys.argv) > 2 else '-', 'home private:', e.private(d))
