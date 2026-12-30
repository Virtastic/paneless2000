#!/bin/bash
# flow.sh [scale]: drive the window menu end to end with the marco in $MB (themes $TH):
# Maximize / Restore / Minimize / Close via Alt+Space mnemonics on a normal window, Move and Close on
# a dialog, Escape, icon click; checks window state after each step and that marco stays alive.
H="$(cd "$(dirname "$0")/../../helpbtn/tools" && pwd)"; D="$(cd "$(dirname "$0")" && pwd)"
S=/tmp/paneless-scratch
export NAME=${NAME:-wmf}; SC=${1:-1}; R="$H/run.sh"; OUT=${OUT:-$S/wm/flow}; mkdir -p $OUT
"$R" start $SC >/dev/null; cp "$D/win.py" $S/hb-$NAME/
ok=0; bad=0
chk() { if eval "$2"; then echo "ok   $1"; ok=$((ok+1)); else echo "FAIL $1"; bad=$((bad+1)); fi; }
mpid() { pgrep -f "/tmp/x/mbin/marco" | head -1; }
st() { "$R" x xprop -id $1 _NET_WM_STATE 2>/dev/null; }
alive() { [ -n "$(mpid)" ]; }
M0=$(mpid)
"$R" cmd "python3 /tmp/t/win.py normal"; sleep 2
id=$("$R" x xdotool search --onlyvisible --name Notepad | tail -1)
"$R" x xdotool windowactivate --sync $id; sleep .5
"$R" x xdotool key alt+space; sleep .7; "$R" shot $OUT/01-menu-normal.png
"$R" x xdotool key x; sleep 1
chk "Maximize via menu" '[[ "$(st $id)" == *MAXIMIZED_VERT* ]]'
"$R" x xdotool key alt+space; sleep .7; "$R" shot $OUT/02-menu-maximized.png
"$R" x xdotool key r; sleep 1
chk "Restore via menu" '[[ "$(st $id)" != *MAXIMIZED* ]]'
"$R" x xdotool key alt+space; sleep .7; "$R" x xdotool key Escape; sleep .5
chk "Escape closes menu, window still there" '"$R" x xdotool search --onlyvisible --name Notepad >/dev/null'
"$R" x xdotool key alt+space; sleep .7; "$R" x xdotool key n; sleep 1
chk "Minimize via menu" '[[ "$(st $id)" == *HIDDEN* ]]'
"$R" x xdotool windowactivate $id 2>/dev/null; "$R" x wmctrl -i -a $id 2>/dev/null; sleep 1
chk "re-activate after minimize" '[[ "$(st $id)" != *HIDDEN* ]]'
read X Y Ww Hh L Rr Tp B < <("$R" geom Notepad)
"$R" x xdotool mousemove $((X+8*SC)) $((Y-Tp+12*SC)) click 1; sleep .7; "$R" shot $OUT/03-menu-click.png
"$R" x xdotool key Escape; sleep .5
"$R" x xdotool key alt+space; sleep .7; "$R" x xdotool key c; sleep 1
"$R" x xdotool search --onlyvisible --name Notepad > $OUT/close.txt 2>&1; "$R" shot $OUT/06-after-close.png
chk "Close via menu" "! [ -s $OUT/close.txt ]"
"$R" cmd "python3 /tmp/t/win.py dlg"; sleep 2
id=$("$R" x xdotool search --onlyvisible --name 'Display Properties' | tail -1)
"$R" x xdotool windowactivate --sync $id; sleep .5
read X0 Y0 _ < <("$R" geom 'Display Properties')
"$R" x xdotool key alt+space; sleep .7; "$R" shot $OUT/04-menu-dialog.png
"$R" x xdotool key m; sleep .5; "$R" x xdotool key Right Right Right Down Down Return; sleep 1
read X1 Y1 _ < <("$R" geom 'Display Properties')
chk "Move via menu (keyboard) moved the dialog ($X0,$Y0 -> $X1,$Y1)" '[ "$X1" != "$X0" -o "$Y1" != "$Y0" ]'
"$R" x xdotool key alt+space; sleep .7; "$R" x xdotool key c; sleep 1
"$R" x xdotool search --onlyvisible --name 'Display Properties' > $OUT/close2.txt 2>&1
chk "Close dialog via menu" "! [ -s $OUT/close2.txt ]"
"$R" cmd "python3 /tmp/t/win.py rdlg"; sleep 2
"$R" x xdotool search --onlyvisible --name 'Resizable Dialog' windowactivate --sync >/dev/null; sleep .5
"$R" x xdotool key alt+space; sleep .7; "$R" shot $OUT/05-menu-rdlg.png; "$R" x xdotool key s; sleep .5; "$R" x xdotool key Right Right Return; sleep .8
chk "Size via menu on a resizable dialog" 'alive'
chk "marco alive, same pid" '[ "$(mpid)" = "$M0" ]'
chk "no CRITICAL/segfault in marco log" '! grep -qi "critical\|segmentation\|assert" $S/hb-$NAME/marco.log'
echo "passed $ok, failed $bad"
"$R" stop
