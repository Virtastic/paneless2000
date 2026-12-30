#!/bin/bash
# a drive pulled out while the taskbar icon is switched off: the box offers the icon. t-offer.sh SCALE OUTDIR
cd "$(dirname "$0")"; ./cycle.sh $1 balloon >/dev/null; ./run.sh in 'mkdir -p ~/.config/paneless; : > ~/.config/paneless/hotplug-icon-off'; ./run.sh bg 'exec paneless-tray' >/dev/null; sleep 3
./run.sh in 'python3 /tmp/k/ctl.py add usb 1'; sleep 2; ./run.sh shot $2/usb-off.png; ./run.sh in 'python3 /tmp/k/ctl.py rm usb'; sleep 2; ./run.sh shot $2/unsafe-offer.png
./run.sh x xdotool key alt+i; sleep .5; ./run.sh x xdotool key Return; sleep 1; ./run.sh in 'ls ~/.config/paneless/hotplug-icon-off 2>/dev/null || echo "icon switched on again"'; ./run.sh stop
