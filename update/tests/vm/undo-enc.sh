cd /root; printf '[r]\nextendedKeyUsage=1.3.6.1.4.1.311.10.3.4.1\n' > x.cnf
openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj /CN=agent -addext extendedKeyUsage=1.3.6.1.4.1.311.10.3.4.1 -keyout a.key -out a.pem 2>/dev/null
python3 -I - <<'P' | PKEXEC_UID=1000 /usr/local/libexec/paneless-efs-helper; echo "enroll rc $?"
import json; print(json.dumps({"do":"enroll","password":open('/root/pw').read().strip(),"agent":open('/root/a.pem').read()}))
P
U=$(id -nu 1000); D=$(dirname $(find /usr/lib -name efs.py | head -1))
asowner "mkdir -p /home/$U/Secret; echo hello > /home/$U/Secret/a.txt; cd $D; python3 -c \"
import sys; sys.path.insert(0,'$D'); import efs
print('run', efs.run(['/home/$U/Secret'], True, True, lambda *a, **k: True))
print(efs.encrypted('/home/$U/Secret/a.txt'))\""
/usr/local/libexec/paneless-efs-helper left; echo "left rc $?"
undo() { PKEXEC_UID=1000 /usr/lib/paneless/update/engine launch --no-window; python3 -I /root/drive.py "undo 21" | tail -n 1; head -n 1 /usr/share/paneless/release; }
undo
