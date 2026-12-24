#!/bin/bash
# click at x y inside the window titled $1 (client coordinates)
D="$(dirname "$0")"; n=$(printf %s "$1" | sed 's/[()]/\\&/g'); shift
for i in 1 2 3 4 5 6 7 8; do                  # the search fails when some window goes away while it looks
  w=$("$D/run.sh" x xdotool search --onlyvisible --name "^$n\$" 2>/dev/null | tail -1); [ -n "$w" ] && break; sleep 0.4
done
[ -n "$w" ] || { echo "no window: $n"; exit 1; }
"$D/run.sh" x xdotool windowactivate --sync $w 2>/dev/null; sleep 0.15; "$D/run.sh" x xdotool mousemove --window $w $1 $2 click ${3:-1}; sleep ${WAIT:-0.7}
