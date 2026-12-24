#!/bin/bash
# one line: stacking order bottom>top by class, and the active window (runs inside the harness)
a=$(xprop -root _NET_ACTIVE_WINDOW | sed 's/.*# //'); o=
for i in $(xprop -root _NET_CLIENT_LIST_STACKING | sed 's/.*# //;s/,//g'); do o="$o > $(xprop -id $i WM_CLASS | sed 's/.*= "//;s/".*//')"; done
echo "STACK$o | active: $(xprop -id $a WM_CLASS 2>/dev/null | sed 's/.*= "//;s/".*//')"
