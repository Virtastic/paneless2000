#!/bin/bash
# cut.sh BASE NAME DISPLAY PERCENT|none power|kill [what] [later]: a full run on a copy of BASE, cut off at PERCENT, then started again and compared with snap/REF
H=$(cd "$(dirname "$0")" && pwd); export W=${W:-/var/tmp/paneless-update}; t=$H/t.sh; B=$1; N=$2; D=$3; P=$4; M=${5:-power}; A=${6:-start archive}; L=${7:-0}; R=${REF:-$W/snap/ref3}
"$H/fork.sh" "$B" "$N"; $t "$N" start "$D"; $t "$N" up >/dev/null
$t "$N" r "curl -fsS http://10.0.2.2:8157/inst.sh > /root/inst.sh; curl -fsS http://10.0.2.2:8157/drive.py > /root/drive.py" 20
case $A in start*) $t "$N" r "bash /root/inst.sh ${DEB:-}" 90 | tail -1 ;; undo*) $t "$N" r "PKEXEC_UID=1000 /usr/lib/paneless/update/engine launch --no-window" 20 ;; esac
[ -z "${PRE:-}" ] || $t "$N" r "$PRE" 60
if [ "$P" = none ]; then $t "$N" r "python3 -I /root/drive.py '$A'" 170 | tail -2; $t "$N" r 'sync; systemctl reboot --no-block' 5; sleep 12
elif [ "$M" = power ]; then
  (cd "$W/vm" && python3 -I "$H/watchcut.py" "$N" "$P" "$L" "$A")
  $t "$N" kill; sleep 1; $t "$N" start "$D"
else $t "$N" r "CUT=$P HOW=kill python3 -I /root/drive.py '$A'; for i in \$(seq 90); do sleep 1; [ -e /var/lib/paneless/update/pending ] || break; done; tail -1 /var/log/svcpack.log; sync; systemctl reboot --no-block" 150; sleep 12; fi
$t "$N" up
$t "$N" r 'for i in $(seq 60); do systemctl is-active -q paneless-update-resume || [ "$(systemctl show -p ActiveState --value paneless-update-resume)" = activating ] || break; sleep 1; done; cat /usr/share/paneless/release 2>/dev/null | head -1; ls /var/lib/paneless/update; grep -aE "try|taking|!!|going on|done:|undone|cleaned" /var/log/svcpack.log | cut -c1-200 | tail -12; systemctl --failed --no-legend; dpkg --audit; systemd-analyze | head -1' 100
$t "$N" r 'systemctl reboot --no-block' 5; sleep 12; $t "$N" up >/dev/null
$t "$N" r "python3 -I /root/snap.py > /tmp/after; curl -fsS -T /tmp/after http://10.0.2.2:8158/$N; ls /boot /boot/grub | grep -c w2k" 170
[ -e "$R" ] && python3 "$H/../compare.py" "$W/snap/$N" "$R" -v > "$W/snap/$N.diff"; [ -e "$R" ] && sed -n '/^!!/,/^[^ !]/p' "$W/snap/$N.diff"
$t "$N" off; [ -n "${KEEP:-}" ] || rm -f "$W/vm/$N.raw" "$W/vm/$N-vars.fd"
