U=$(id -nu 1000); D=$(dirname $(find /usr/lib -name efs.py | head -1))
asowner "cd $D; python3 -c \"
import sys; sys.path.insert(0,'$D'); import efs
efs.run(['/home/$U/Secret'], False, True, lambda *a, **k: True); print(efs.encrypted('/home/$U/Secret/a.txt'), open('/home/$U/Secret/a.txt').read())\""
/usr/local/libexec/paneless-efs-helper left; echo "left rc $?"
PKEXEC_UID=1000 /usr/lib/paneless/update/engine launch --no-window; python3 -I /root/drive.py "undo 21" | tail -n 1; cat /usr/share/paneless/release
