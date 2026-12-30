#!/bin/bash
# final.sh SCALE: regression of the finished state. SCALE 1 = 800x600, 2 = 2400x1600
D="$(dirname "${BASH_SOURCE[0]}")"; W=/var/tmp/paneless-tray/w; S=${1:-1}; [ $S = 2 ] && R=2400x1600 || R=800x600; SW=${R%x*} SH=${R#*x}
ALL='{"battery":{"percent":54,"state":"discharging","time":11100},"ac":false,"usb":1,"lan":"connected","wifi":78,"bt":"paired"}'
X() { "$D/h" x xdotool "$@"; }; IN() { "$D/in" "$1"; }; say() { printf '%-44s %s\n' "$1" "$2"; }
names() { "$D/icons.sh" | sed 's/.*[0-9]px "\(.*\)" .*/\1/' | tr '\n' '|'; }
wins() { IN 'wmctrl -l' | grep -v xfce4-panel | cut -d' ' -f5- | tr '\n' ';'; }
closeall() { IN 'for i in $(wmctrl -l | grep -v xfce4-panel | cut -d" " -f1); do wmctrl -i -c $i; done'; sleep 1; }
want="Power Meter|Unplug or Eject Hardware|Volume|Local Area Connection|Wireless Network Connection|Bluetooth Devices|"
chk() { [ "$2" = "$want" ] && say "$1" ok || say "$1" "WRONG: $2"; }
echo "$ALL" > $W/hw.json; TENV="--setenv MOCKNET 1" "$D/h" start $R $S; sleep 1
chk "icons after login" "$(names)"; "$D/h" shot $W/f$S-login.png; "$D/m" -s $S $W/f$S-login.png | sed -n '1,4p'
y=$((SH-13*S)); for n in 1 2 3 4 5 6; do x=$((SW - S*(76+18*6+2) + S*(4+18*(n-1)+8))); X mousemove $x $y; sleep .3; X click --repeat 2 --delay 90 1; sleep 3.5; say "double click icon $n" "$(wins)"; closeall; done
X mousemove $((SW-40*S)) $y; sleep .3; X click 1; sleep 1.5; say "single click clock" "$(wins)"; X click --repeat 2 --delay 90 1; sleep 3.5; say "double click clock" "$(wins)"; closeall
IN 'xfce4-panel -r'; sleep 6; chk "after a panel restart" "$(names)"
IN 'python3 /w/clk.py off'; sleep 5; chk "Show clock off" "$(names)"; "$D/h" shot $W/f$S-noclock.png; IN 'python3 /w/clk.py on'; sleep 5; chk "Show clock on" "$(names)"
IN 'paneless-taskbar quicklaunch'; sleep 5; "$D/h" shot $W/f$S-noql.png; IN 'paneless-taskbar quicklaunch'; sleep 5; chk "Quick Launch off and on" "$(names)"; IN 'bash /w/ids.sh'
"$D/h" shot $W/f$S-end.png; echo "end:"; "$D/m" -s $S $W/f$S-end.png | sed -n '1,4p'; grep -h Traceback $W/tray.log $W/nettray.log | sort | uniq -c
