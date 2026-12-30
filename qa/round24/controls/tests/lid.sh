#!/bin/bash
# lid.sh NAME two|locked|gaveup|busy|one: closes the lid of the test machine (tests/lid.py) and says whether the computer sleeps. The user is logged
# on, his lid is set to Hibernate, C:\hiberfil.sys is there, the machine runs with HC=qemu-xhci,msi=on,msix=off. The machine is on when it starts.
T=$(cd "$(dirname "$0")/../../../../update/tests/vm" && pwd)/t.sh; N=$1
r() { "$T" $N r "$@"; }
state() { "$T" $N hmp info status 2>/dev/null | grep -o 'running\|suspended' || echo off; }
case $2 in
 two) r 'systemctl is-active -q second || systemd-run -q --unit=second -p PAMName=login -p User=u2 -p TTYPath=/dev/tty5 -p StandardInput=tty -p StandardOutput=tty bash -c "sleep 100000"' ;;
 locked) r 'insession "dm-tool switch-to-greeter"; sleep 4' ;;
 gaveup) r 'systemctl stop second 2>/dev/null; mkdir -p /run/systemd/system/systemd-hibernate.service.d; cp /boot/grub/grubenv /root/grubenv.keep; chattr +i /hiberfil.sys; true' ;;
 busy) r 'systemctl stop second 2>/dev/null; systemd-run -q systemd-inhibit --what=sleep --who=Updates --why=test --mode=block sleep 25' ;;       # lid set to anything that sleeps
 one) r 'systemctl stop second 2>/dev/null; chattr -i /hiberfil.sys; true' ;;
esac
r '(sleep 1; echo close > /run/lid) &' 9
for i in $(seq 45); do s=$(state); [ "$s" = running ] || break; sleep 1; done
echo "$2: $s after $i s"
[ "$s" = suspended ] || exit
sleep 2; "$T" $N hmp system_wakeup >/dev/null; sleep 5; r 'echo open > /run/lid; chattr -i /hiberfil.sys; cat /run/paneless-hibernate/failed 2>/dev/null; true' 20
