rm -f /run/pw
echo 'test:files-102' | chpasswd; useradd -m -s /bin/bash anna 2>/dev/null; echo 'anna:anna-102' | chpasswd
rm -rf /.fscrypt/protectors/* /.fscrypt/policies/*
set -x
P() { fscrypt "$@"; echo "rc=$?"; }
P metadata create protector / --source=raw_key --name=recovery --key=/run/rk --quiet
printf 'files-102\n' | fscrypt metadata create protector / --source=pam_passphrase --user=test --quiet; echo rc=$?
R=$(fscrypt status / | awk '/raw key/{print $1}'); L=$(fscrypt status / | awk '/login protector for test/{print $1}')
P metadata create policy / --protector=/:$R --key=/run/rk --quiet
POL=$(ls /.fscrypt/policies | head -n1); echo $POL; ls -la /.fscrypt/policies
printf 'files-102\n' | fscrypt metadata add-protector-to-policy --protector=/:$L --policy=/:$POL --unlock-with=/:$R --key=/run/rk --quiet; echo rc=$?
fscrypt status /
mkdir -p /var/lib/x/test/enc; chown -R test:test /var/lib/x/test; chmod 700 /var/lib/x/test
printf 'files-102\n' | fscrypt encrypt /var/lib/x/test/enc --policy=/:$POL --unlock-with=/:$L --user=test --quiet; echo rc=$?
fscrypt status /var/lib/x/test/enc
ls -la /var/lib/x/test /.fscrypt/policies
cat > /tmp/as.sh <<'X'
set -x
cd; P=$1; mkdir -p t/a t/b; echo hello > t/a/f; echo two > t/a/g
python3 /tmp/pol.py t/b $P       # user sets a policy on an empty folder
cp t/a/f /var/lib/x/test/enc/f && mv /var/lib/x/test/enc/f t/a/f && python3 /tmp/pol.py t/a/f; cat t/a/f; stat -c %i t/a/f
ln t/a/f t/b/f; ls -li t/b; python3 - <<'Y'
import os
try: os.rename(os.path.expanduser('~/t/a/g'), os.path.expanduser('~/t/b/g'))
except OSError as e: print('plain into encrypted:', e)
Y
mkdir t/b/sub; python3 /tmp/pol.py t/b/sub
python3 - <<'Y'
import ctypes, os
l=ctypes.CDLL(None, use_errno=True); h=os.path.expanduser('~/t/')
print('exchange', l.renameat2(-100, (h+'a').encode(), -100, (h+'b').encode(), 2), ctypes.get_errno())
Y
ls -laR t; lsattr -d t/a t/a/f t/b
mv t/a/sub t/subout; python3 /tmp/pol.py t/subout; rmdir t/subout
X
su test -c "bash /tmp/as.sh $POL"
echo "root reads:"; cat /home/test/t/a/f; su anna -c "cat /home/test/t/a/f"
