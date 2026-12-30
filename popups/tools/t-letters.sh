#!/bin/bash
# with keys/ loaded: a letter typed elsewhere never answers a box; the balloon service stays while its box is open. t-letters.sh
K=/tmp/paneless-scratch/popups; cd "$(dirname "$0")"; export KEYS=1; ./run.sh stop >/dev/null 2>&1; ./mklayer.sh
B=$K/new/usr/local/lib/paneless/filedlg/paneless-balloon; sed -i 's/^IDLE_EXIT = .*/IDLE_EXIT = 6/' $B; grep -n "^IDLE_EXIT" $B; NOLAYER=1 ./cycle.sh 1 balloon tray xfpm >/dev/null
c() { ./run.sh in "python3 /tmp/k/ctl.py $*"; }; bal() { ./run.sh in "pgrep -f '[f]iledlg/paneless-balloon' >/dev/null && echo '  service running' || echo '  service gone'"; }
win() { echo "$1: $(./run.sh x xdotool search --onlyvisible --name "$2" 2>/dev/null | wc -l) window(s)"; }; key() { ./run.sh x xdotool key "$1"; sleep 1; }
c ac 0; c batt 10 2 3; sleep 2; win "low battery" 'Low Battery'; sleep 15; win "15 s later" 'Low Battery'; bal; key o; win "after letter o" 'Low Battery'; key Return; win "after Return" 'Low Battery'; sleep 14; bal
./run.sh in "notify-send 'Printer added' test"; sleep 1; echo "after a notice"; bal
./run.sh bg 'echo $$ > /tmp/t/hang.pid; exec python3 /tmp/k/hang.py' >/dev/null; sleep 2; ./run.sh in 'kill -STOP $(cat /tmp/t/hang.pid)'
eval $(./run.sh x xdotool search --onlyvisible --name 'Untitled - Notepad' getwindowgeometry --shell | grep -E '^(X|Y|WIDTH)='); ./run.sh x xdotool mousemove $((X+WIDTH-8)) $((Y-9)); sleep .3; ./run.sh x xdotool click 1; sleep 8
win "End Program" 'End Program'; key e; win "after letter e" 'End Program'; key alt+e; sleep 1; win "after Alt+E" 'End Program'; ./run.sh in 'kill -0 $(cat /tmp/t/hang.pid) 2>/dev/null && echo "program still there" || echo "hung program ended"'
./run.sh stop
