curl -s http://10.0.2.2:8157/r22/files/pw > /run/pw; curl -s http://10.0.2.2:8157/r22/files/pol.py > /root/pol.py; chmod 755 /root; chmod 644 /root/pol.py; cp /root/pol.py /tmp/pol.py
set -x
head -c 32 /dev/urandom > /run/rk; chmod 600 /run/rk
fscrypt metadata create protector / --source=raw_key --name=recovery --key=/run/rk --quiet; echo rc=$?
fscrypt metadata create protector / --source=pam_passphrase --user=test --quiet < /run/pw; echo rc=$?
fscrypt status /
ls -la /.fscrypt/*
