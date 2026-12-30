cat > /tmp/b.py <<'P'
import sys,os; sys.path[:0]=['/usr/lib/paneless-systools']
import ntbackup_engine as N, inspect, shutil, glob, subprocess
os.chdir(os.path.expanduser('~'))
print(inspect.signature(N.backup), inspect.signature(N.restore))
W=os.path.expanduser('~/My Documents/Work')
open(W+'/big.bin','wb').write(os.urandom(3*1024*1024+17)); open(W+'/empty','w').close()
f='/home/test/t.bkf.tar.zst'
r=N.backup(f, [os.path.expanduser('~/My Documents')], [], 'x'); print({k:r[k] for k in ('files','skipped')})
raw=subprocess.run(['zstd','-dcq',f],capture_output=True).stdout
print('plain text in backup', b'secret\n' in raw, open(W+'/big.bin','rb').read()[:64] in raw)
v=N.verify(f) if 'verify' in dir(N) else None; print('verify', v)
os.makedirs('/home/test/back',exist_ok=True)
r=N.restore(f, ['home/test/My Documents'], '/home/test/back'); print({k:r.get(k) for k in ('files','skipped')})
print(subprocess.run('lsattr -R /home/test/back | grep -E "^-+E"; diff -r "/home/test/My Documents" "$(find /home/test/back -name "My Documents")" && echo same; ls -la "$(find /home/test/back -name Work)"',shell=True,capture_output=True,text=True))
P
su test -c 'python3 /tmp/b.py' 2>&1 | sed 's/\\n/\n/g'
