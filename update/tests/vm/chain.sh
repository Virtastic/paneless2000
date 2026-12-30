#!/bin/bash
# chain.sh DISPLAY: release 1 -> 2 -> 3, compare with 1 -> 3 (snap/ref3); then remove 3 and 2, compare with the state before (snap/used11.before)
H=$(cd "$(dirname "$0")" && pwd); export W=${W:-/var/tmp/paneless-update}; t=$H/t.sh; N=chain; D=$1
boot() { $t $N r 'sync; systemctl reboot --no-block' 5; sleep 12; $t $N up >/dev/null; sleep 3; $t $N r 'head -1 /usr/share/paneless/release; dpkg-query -W windows-2000-update; ls /var/lib/paneless/update; systemctl --failed --no-legend; dpkg --audit' 20; }
snap() { $t $N r "python3 -I /root/snap.py > /tmp/after; curl -fsS -T /tmp/after http://10.0.2.2:8158/$1" 170; python3 "$H/../compare.py" "$W/snap/$1" "$W/snap/$2" -v > "$W/snap/$1.diff"; echo "--- $1 against $2"; grep -v '^    ' "$W/snap/$1.diff"; sed -n '/^!!/,/^[^ !]/p' "$W/snap/$1.diff"; }
"$H/fork.sh" used11 $N; $t $N start "$D"; $t $N up
$t $N r 'curl -fsS http://10.0.2.2:8157/inst.sh > /root/inst.sh; bash /root/inst.sh Windows2000-Update-2.deb; python3 -I /root/drive.py "start archive"' 170; boot
echo "=== the same file again"; $t $N r 'bash /root/inst.sh Windows2000-Update-2.deb; python3 -I /root/drive.py "start archive"; systemctl restart paneless-update; python3 -I /root/drive.py bye & sleep 5; dpkg-query -W windows-2000-update; cat /var/lib/paneless/update/installed.json' 100
$t $N r 'bash /root/inst.sh; python3 -I /root/drive.py "start archive"' 170; boot; boot; snap chain3 ref3
echo "=== an older file"; $t $N r 'bash /root/inst.sh Windows2000-Update-2.deb; python3 -I /root/drive.py "start archive"' 100
$t $N r 'systemctl restart paneless-update; python3 -I /root/drive.py bye & sleep 5; echo; dpkg-query -W windows-2000-update; python3 /usr/lib/paneless/arp.d/update list 2>&1 | head; PKEXEC_UID=1000 /usr/lib/paneless/update/engine launch --no-window; python3 -I /root/drive.py "undo 2"; PKEXEC_UID=1000 /usr/lib/paneless/update/engine launch --no-window; sleep 2; python3 -I /root/drive.py "undo 3"' 170; boot
$t $N r 'PKEXEC_UID=1000 /usr/lib/paneless/update/engine launch --no-window; python3 -I /root/drive.py "undo 2"' 170; boot; boot; snap chain0 used11.before
$t $N off; rm -f "$W/vm/$N.raw" "$W/vm/$N-vars.fd"
