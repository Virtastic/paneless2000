#!/bin/bash
# switches.sh KEY: with real clicks, turn the three taskbar-icon switches off and on again; lists the icons after each
D="$(dirname "${BASH_SOURCE[0]}")"; W=/var/tmp/paneless-tray/w
X() { "$D/h" x xdotool "$@"; }
names() { "$D/icons.sh" | sed 's/.*px "\(.*\)" .*/\1/' | tr '\n' '|'; echo; }
flip() { "$D/in" "$1 > /w/dlg-$2.log 2>&1" & sleep 5; X mousemove $3 $4 click 1; sleep .4; X mousemove $5 $6 click 1; sleep 2.5; echo -n "$2: "; names; }
all() { flip "paneless-cpl2 connection $1 'Local Area Connection' Realtek ethernet 1234" conn 250 446 376 492
        flip "paneless-cpl sounds" sound 239 457 396 510; flip "paneless-cpl2 power Advanced" power 241 209 395 501; "$D/in" 'cat ~/.config/paneless/tray.conf' | tr '\n' ' '; echo; }
echo -n "start: "; names; all "$1"
ON='{"battery":{"percent":100,"state":"full"},"ac":true,"usb":1,"lan":"connected","wifi":78,"bt":"paired"}'
echo '{"battery":{"percent":54,"state":"discharging"},"ac":false,"usb":1,"lan":"connected","wifi":78,"bt":"paired"}' > $W/hw.json; sleep 2.5; echo -n "on batteries: "; names
echo "$ON" > $W/hw.json; sleep 2; echo -n "back on AC: "; names; all "$1"
