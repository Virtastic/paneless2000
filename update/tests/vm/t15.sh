#!/bin/bash
# t15.sh DISPLAY: an updated machine (ref3) and a used release 1 to the newest trial image; both against the image's own list; then one removal
H=$(cd "$(dirname "$0")" && pwd); export W=${W:-/var/tmp/paneless-update}; t=$H/t.sh; D=$1; PW=$(cat "$W/testpw")
for B in ref3 used11; do N=t15$B; "$H/fork.sh" $B $N; $t $N start "$D"; $t $N up
 $t $N r 'curl -fsS http://10.0.2.2:8157/inst.sh > /root/inst.sh; F=/home/test/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml; sed -i "s/name=\"sort-order\" type=\"empty\"/name=\"sort-order\" type=\"uint\" value=\"4\"/" $F; bash /root/inst.sh trial15.deb; python3 -I /root/drive.py "start archive"; grep -a "plan:" /var/log/svcpack.log | tail -1' 170
 $t $N r 'sync; systemctl reboot --no-block' 5; sleep 14; $t $N up; $t $N type "$PW"; $t $N key ret; sleep 22; $t $N pic desk
 $t $N r 'cat /home/test/.config/paneless/update-steps.log; grep sort-order /home/test/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml; systemctl --failed --no-legend; dpkg --audit; python3 -I /root/snap.py > /tmp/after; curl -fsS -T /tmp/after http://10.0.2.2:8158/'$N 170
 python3 "$H/../against-list.py" "$W/snap/$N" "$W/rel15/4.json.xz"
 [ $B = ref3 ] && { $t $N r 'PKEXEC_UID=1000 /usr/lib/paneless/update/engine launch --no-window; python3 -I /root/drive.py "undo 4" | tail -1; sync; systemctl reboot --no-block' 170; sleep 14; $t $N up; $t $N r "python3 -I /root/snap.py > /tmp/after; curl -fsS -T /tmp/after http://10.0.2.2:8158/${N}undone" 170; python3 "$H/../compare.py" "$W/snap/${N}undone" "$W/snap/ref3"; }
 $t $N off; rm -f "$W/vm/$N.raw" "$W/vm/$N-vars.fd"; done
