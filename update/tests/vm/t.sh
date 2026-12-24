#!/bin/bash
# t.sh NAME start DISPLAY | pic FILE | r COMMAND [sec] | off | kill | wait | anything of qmp.py. Starts and stops only the VM of that name.
H=$(cd "$(dirname "$0")" && pwd); W=${W:-/var/tmp/ment2k-update}; N=$1; C=$2; shift 2; export W
q() { python3 -I "$H/qmp.py" "$W/vm/$N.qmp" "$@"; }
case $C in
 start) D=$1; shift; setsid "$H/vm.sh" "$N" "$D" "$@" >/dev/null 2>&1 & for i in $(seq 100); do [ -S "$W/vm/$N.ser" ] && break; sleep .1; done ;;
 pic) mkdir -p "$W/shots/$N"; q shot "$W/shots/$N/$1.png" >/dev/null; echo "$W/shots/$N/$1.png" ;;
 r) "$H/sh.py" "$N" "$@" ;;
 up) for i in $(seq 60); do "$H/sh.py" "$N" 'systemctl is-active display-manager >/dev/null && echo up' 5 2>/dev/null | grep -q up && { echo up; exit; }; sleep 2; done; echo "not up"; exit 1 ;;
 off) "$H/sh.py" "$N" 'sync; systemctl poweroff --no-block' 10; for i in $(seq 90); do pgrep -f "[w]2k-upd-$N -enable-kvm" >/dev/null || { echo off; exit; }; sleep 1; done; echo "still on"; exit 1 ;;
 kill) pkill -9 -f "[w]2k-upd-$N -enable-kvm"; sleep .5; echo killed ;;
 *) q "$C" "$@" ;;
esac
