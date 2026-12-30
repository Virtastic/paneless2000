N=/usr/local/lib/paneless/cmd/winnet
pgrep -a gvfsd
systemctl disable --now acme-agent 2>/dev/null; systemctl mask acme-agent 2>/dev/null
echo "masked:"; asowner 'python3 /tmp/lsvc2.py' | grep -i acme
systemctl unmask acme-agent 2>/dev/null; echo "unmasked, off:"; asowner 'python3 /tmp/lsvc2.py' | grep -iE '^acme|^all'
asowner "$N net stop workstation; $N net start | grep -c Workstation; $N net start workstation; $N net start | grep -c Workstation; $N net start workstation; $N net stop 'System Event Notification'; $N net start 'Startup Picture'"
systemctl reset-failed dmesg; rm -r /run/systemd/system/dmesg.service.d; systemctl daemon-reload; echo "after reset:"; asowner 'python3 /tmp/lsvc2.py' | grep -E '^all|Startup Log'
dpkg -P acme-backup | tail -1; systemctl daemon-reload; asowner 'python3 /tmp/lsvc2.py' | grep -E '^all|cme'
cat > /tmp/x.py <<'P'
import sys; sys.path[:0]=['/usr/local/lib/paneless/admintools']
import regedit, snap_sysinfo, svcnames
k=regedit.ServicesKey(); l=k.load_subkeys(); n=[x.name for x in l]; print('registry',len(n),[x for x in ('lanmanworkstation','SENS','Drivers','SamSs') if x in n])
s=snap_sysinfo.services(); print('msinfo32',len(s),s[-1])
print([svcnames.source(x) for x in ('systemd-logind','accounts-daemon','bluetoothd','pipewire','unix_chkpwd','ufw')], svcnames.event('39f53479d3a045ac8e11786248231fbf','console-setup.service',''), svcnames.component('graphical-session.target'))
sys.path[:0]=['/usr/lib/paneless/pkginstall']; import polkit_words as p; print([p._service(x) for x in ('accounts-daemon.service','console-setup.service','cups.service','dmesg.service')])
P
asowner 'python3 /tmp/x.py' 2>&1 | grep -v Warn; ls /usr/local/lib/paneless/admintools | grep pyc
python3 /tmp/lsvc2.py | head -1
