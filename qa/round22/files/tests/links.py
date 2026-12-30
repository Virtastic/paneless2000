"""As root in a throw-away machine: a user's own links must not lead the root helper out of his work folder.  links.py HELPER"""
import json, os, pwd, secrets, shutil, subprocess, sys
H = sys.argv[1]; NAME = 'vera'; W = '/tmp/links'; V = '/srv/victim'
subprocess.run(['userdel', '-r', NAME], capture_output=True)
subprocess.run(['useradd', '-m', '-s', '/bin/bash', NAME], check=True)
pw = secrets.token_hex(9); subprocess.run(['chpasswd'], input='%s:%s' % (NAME, pw), text=True, check=True)
uid = pwd.getpwnam(NAME).pw_uid
env = {k: v for k, v in os.environ.items() if k != 'PKEXEC_UID'}
subprocess.run([H, 'forget', str(uid)], env=env); shutil.rmtree('/var/lib/paneless/efs/work/%d' % uid, ignore_errors=True)    # of the user of the last run
shutil.rmtree(W, ignore_errors=True); os.mkdir(W)
subprocess.run('openssl req -x509 -newkey rsa:2048 -nodes -keyout %s/k -out %s/c -subj /CN=Agent -days 30 -addext extendedKeyUsage=1.3.6.1.4.1.311.10.3.4.1' % (W, W), shell=True, check=True, capture_output=True)
def ask(**r):
    p = subprocess.run([H], input=json.dumps(r), text=True, capture_output=True, env=dict(os.environ, PKEXEC_UID=str(uid)))
    return p.returncode, p.stderr.strip()[-200:]
def me(cmd): return subprocess.run(['setpriv', '--reuid=%d' % uid, '--regid=%d' % uid, '--clear-groups', 'sh', '-c', cmd], capture_output=True, text=True, cwd='/')
def own(p): s = os.stat(p); return s.st_uid, oct(s.st_mode & 0o7777)
ok = True
def check(what, good, more=''):
    global ok; ok &= bool(good); print('PASS' if good else 'FAIL', what, more)
r = ask(do='enroll', password=pw, agent=open(W + '/c').read()); check('enroll', r[0] == 0, r)
w = '/var/lib/paneless/efs/work/%d' % uid; check('work folder belongs to the user', own(w) == (uid, '0o700') and own(w + '/plain') == (uid, '0o700'))
shutil.rmtree(V, ignore_errors=True); os.mkdir(V, 0o755); open(V + '/secret', 'w').write('x')
me('rmdir %s/plain; ln -s %s %s/plain' % (w, V, w)); check('the link is there', os.path.islink(w + '/plain'))
r = ask(do='new-key', password=pw); check('a link to a system folder: it stays root\'s', own(V) == (0, '0o755'), (own(V), r))
os.chown(V, 0, 0); os.chmod(V, 0o755); me('rm %s/plain; mkdir -m 700 %s/plain' % (w, w))
r = ask(do='new-key', password=pw); check('without the link a new key is made', r[0] == 0, r)
me('mkdir -p ~vera/Work/sub; echo one > ~vera/Work/a.txt; echo two > ~vera/Work/sub/b.txt')
r = subprocess.run(['su', '-', NAME, '-c', 'cd ~/Work/.. && cmd /c "cipher /e /a /s:Work" && cat Work/a.txt Work/sub/b.txt && lsattr -d Work Work/sub Work/a.txt'], capture_output=True, text=True)
print(r.stdout[-700:]); check('a folder with contents is encrypted and readable', r.stdout.count('E---') + sum('E' in l.split()[0] for l in r.stdout.splitlines() if l.strip() and l.split()[0].startswith('---')) >= 3 and 'one' in r.stdout and 'two' in r.stdout)
r = subprocess.run([H, 'left'], capture_output=True, text=True); check('removing the update would be refused', r.returncode == 3, r.stderr.strip())
print('ALL PASS' if ok else 'SOMETHING FAILED')
