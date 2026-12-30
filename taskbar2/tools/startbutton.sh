#!/bin/bash
# startbutton.sh [1|2]: films the Start button (start.sh must run at that scale): every state against the real one
D="$(cd "$(dirname "$0")" && pwd)"; P=$(cd $D/../..; pwd); K=${1:-1}; S=/tmp/paneless-scratch/t3; V=/tmp/paneless-scratch/venv/bin/python
[ $K = 2 ] && G=1600x1200+0+0 || G=800x600+0+0; H=$((600*K)); X=$((30*K)) Y=$((H-13*K)); export K H X Y
wins() { $P/tray/tools/in 'wmctrl -l' | grep -v xfce4-panel | cut -d' ' -f5- | tr '\n' ';'; }
t() { echo "== $1"; $D/rec.sh $S/$2 $3 $G "$4"; $V $D/btnstates.py $P $2 $K; [ -n "$5" ] && echo "   windows: $(wins)"; true; }
[ -z "$ONLY" ] && ONLY="press close quick close2 dbl drag dragsub keys noproc right"
$P/tray/tools/h x xdotool key Escape; sleep .3
for o in $ONLY; do case $o in
press) t "press, hold 1.2 s, release" press 2100 'xdotool mousemove $X $Y; sleep .1; ms down; xdotool mousedown 1; sleep 1.2; ms up; xdotool mouseup 1; sleep .4';;
close) t "second click closes" close 1500 'ms down; xdotool mousedown 1; sleep .3; ms up; xdotool mouseup 1; sleep .8';;
quick) t "quick click (30 ms)" quick 1300 'ms down; xdotool mousedown 1; sleep .03; ms up; xdotool mouseup 1; sleep .8';;
close2) t "quick second click" close2 1300 'ms down; xdotool mousedown 1; sleep .03; ms up; xdotool mouseup 1; sleep .8';;
dbl) t "double click (opens and closes)" dbl 1300 'ms down; xdotool click --repeat 2 --delay 120 1; sleep .8';;
drag) t "press, drag to Run..., release" drag 2600 'ms down; xdotool mousedown 1; sleep .4; for y in 20 40 60 80; do xdotool mousemove $((60*K)) $((H-y*K)); sleep .05; done; ms on-run; sleep .4; ms up; xdotool mouseup 1; sleep 1' w; $D/../../tray/tools/h x xdotool key Escape;;
dragsub) t "press, drag to Settings > Control Panel, release" dragsub 4000 'xdotool mousemove $X $Y; ms down; xdotool mousedown 1; sleep .4; for y in 20 60 100 140 180; do xdotool mousemove $((60*K)) $((H-y*K)); sleep .05; done; sleep .7; for x in 100 150 200; do xdotool mousemove $((x*K)) $((H-184*K)); sleep .05; done; sleep .3; ms up; xdotool mouseup 1; sleep 1.5' w;;
keys) t "Win key opens and closes, Ctrl+Esc opens, Esc closes" keys 4000 'xdotool mousemove $((400*K)) $((200*K)); ms win; xdotool key Super_L; sleep .8; ms win; xdotool key Super_L; sleep .8; ms ctrl-esc; xdotool key ctrl+Escape; sleep .8; ms esc; xdotool key Escape; sleep .4';;
noproc) $P/tray/tools/in "paneless-startmenu --quit"; sleep .5; t "Start menu process not running" noproc 6000 'xdotool mousemove $X $Y; sleep .1; ms down; xdotool mousedown 1; sleep .1; ms up; xdotool mouseup 1; sleep 5';;
right) t "right click on Start" right 1500 'xdotool mousemove $X $Y; ms right; xdotool click 3; sleep 1';;
esac; done
