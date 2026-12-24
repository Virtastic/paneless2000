#!/bin/bash
# "Safe To Remove Hardware" from the icon's menu, from the dialog, and from Thunar's notice. t-safe.sh SCALE OUTDIR
cd "$(dirname "$0")"; k() { ./run.sh x xdotool "$@"; }; ./cycle.sh $1 balloon tray >/dev/null; c() { ./run.sh in "python3 /tmp/k/ctl.py $*"; }; sleep 2
c add usb 1; sleep 2; ./run.sh shot $2/usb.png; read -r X Y < <(./iconpos.sh $1 $2/usb.png); k mousemove $X $Y click 1; sleep 1; k key Down; k key Return; sleep 2; ./run.sh shot $2/safe-menu.png; k key Return; sleep 1
c rm usb; sleep 1; c add usb 1; sleep 2; k mousemove $X $Y click --repeat 2 --delay 90 1; sleep 2; k key alt+s; sleep 1; ./run.sh shot $2/hp-confirm.png; k key Return; sleep 2; ./run.sh shot $2/hp-safe.png; k key Return; sleep .5; k key Escape; sleep .5
./run.sh in "notify-send -a thunar-volman 'Removal' 'The device \"KINGSTON\" can now be safely removed'; notify-send -a Thunar 'x' 'The device \"KINGSTON\" is now safely removed from the system'"; sleep 2; ./run.sh shot $2/safe-notice.png; ./run.sh stop
