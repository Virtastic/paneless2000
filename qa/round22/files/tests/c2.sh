cd /home/test
runuser -u anna -- cat "/home/test/My Documents/Work/a.txt"
runuser -u anna -- cmd /c 'type "C:\home\test\My Documents\Work\a.txt"'
chmod 755 /home/test; runuser -u anna -- cat "/home/test/My Documents/Work/a.txt"; runuser -u anna -- ls "/home/test/My Documents/Work"
truncate -s 60M /root/usb.img; mkfs.vfat -n STICK /root/usb.img >/dev/null; mkdir -p /mnt/usb; mount -o uid=1000 /root/usb.img /mnt/usb
runuser -u test -- cp "/home/test/My Documents/Work/a.txt" /mnt/usb/; runuser -u test -- cmd /c 'copy "C:\home\test\My Documents\Work\a.txt" "C:\mnt\usb\b.txt"'; cat /mnt/usb/a.txt /mnt/usb/b.txt
cat > /tmp/b.py <<'P'
import sys,os; sys.path[:0]=['/usr/lib/paneless-systools']
import ntbackup_engine as N, inspect, shutil, glob, subprocess
os.chdir(os.path.expanduser('~'))
print(inspect.signature(N.backup), inspect.signature(N.restore))
W=os.path.expanduser('~/My Documents/Work')
open(W+'/big.bin','wb').write(os.urandom(3*1024*1024+17)); open(W+'/empty','w').close()
f='/home/test/t.bkf.tar.zst'
r=N.backup([os.path.expanduser('~/My Documents')], f, 'x'); print({k:r[k] for k in ('files','skipped')})
raw=subprocess.run(['zstd','-dcq',f],capture_output=True).stdout
print('plain text in backup', b'secret\n' in raw, open(W+'/big.bin','rb').read()[:64] in raw)
v=N.verify(f) if 'verify' in dir(N) else None; print('verify', v)
os.makedirs('/home/test/back',exist_ok=True)
r=N.restore(f, target='/home/test/back'); print({k:r.get(k) for k in ('files','skipped')})
print(subprocess.run('lsattr -R /home/test/back | grep -E "^-+E"; diff -r "/home/test/My Documents" "$(find /home/test/back -name "My Documents")" && echo same; ls -la "$(find /home/test/back -name Work)"',shell=True,capture_output=True,text=True))
P
su test -c 'python3 /tmp/b.py' 2>&1 | sed 's/\\n/\n/g'
