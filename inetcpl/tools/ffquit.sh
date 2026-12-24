#!/bin/bash
# leave the browser normally: File > Exit (Ctrl+Q)
D="$(dirname "$0")"; export TMO=30
w=$("$D/run.sh" x xdotool search --onlyvisible --name "Microsoft Internet Explorer$" 2>/dev/null | tail -1)
"$D/run.sh" x xdotool windowactivate --sync $w; sleep 0.3; "$D/run.sh" x xdotool key ctrl+q
"$D/run.sh" ex 'p=$(cat /tmp/t/ff.pid); for i in $(seq 60); do kill -0 $p 2>/dev/null || break; sleep 0.2; done; if kill -0 $p 2>/dev/null; then echo "still running"; else rm -f /tmp/t/ff.pid; fi'
