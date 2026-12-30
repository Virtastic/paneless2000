#!/bin/bash
# times.sh PREFIX [scale]: shoot and measure the tray at the clock texts of the real screenshots and the narrowest/widest
D="$(dirname "${BASH_SOURCE[0]}")"; W=/var/tmp/paneless-tray/w; N=${2:-1}
for t in "12:12 PM" "1:15 PM" "1:11 AM" "10:44 AM"; do n=${t// /_}
  "$D/in" "xfconf-query -c xfce4-panel -p /plugins/plugin-12/digital-time-format -s '$t'"; sleep 1.3
  "$D/h" shot $W/$1-$n.png; "$D/m" -s $N $W/$1-$n.png; done
"$D/in" "xfconf-query -c xfce4-panel -p /plugins/plugin-12/digital-time-format -s '%-I:%M %p'"
