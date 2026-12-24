#!/bin/bash
# survey.sh OUTDIR (helpbtn copy of dlgbuttons/tools/survey.sh; also prints WM_PROTOCOLS) : launch each dialog in the running harness (NAME=...), grab it with its marco
# frame, print the frame's allowed actions + MWM hints, close it.
H="$(cd "$(dirname "$0")" && pwd)"; OUT=$1; mkdir -p "$OUT"
R="$H/run.sh"
TARGETS=(
 "display|ment2k-cpl2 display"
 "power|ment2k-cpl2 power"
 "timedate|ment2k-cpl2 timedate"
 "access|ment2k-cpl2 access"
 "intl|ment2k-cpl2 intl"
 "mouse|ment2k-cpl2 mouse"
 "taskbar|ment2k-taskbar-props"
 "folderoptions|ment2k-folderoptions"
 "winver|winver"
 "run|ment2k-run"
 "welcome|ment2k-welcome --force"
 "shutdown|python3 /usr/local/lib/ment2k/shutdown-dialog.py shutdown"
 "logoff|python3 /usr/local/lib/ment2k/shutdown-dialog.py logoff"
 "driveprops|ment2k-drive-properties /home/User"
 "msgbox|python3 /tmp/x/dlgb/msgbox-test.py"
 "fileprops|python3 /tmp/db/tools/fileprops.py /home/User/Desktop"
 "addlocale|python3 /tmp/db/tools/subdlg.py intl 110"
 "stickykeys|python3 /tmp/db/tools/subdlg.py access 206"
 "notepad|ment2k-notepad"
 "demo-normal|python3 /tmp/db/tools/demo.py normal"
 "demo-dlg|python3 /tmp/db/tools/demo.py dlg"
)
for t in "${TARGETS[@]}"; do
  n=${t%%|*}; c=${t#*|}
  [ -n "$ONLY" ] && [[ " $ONLY " != *" $n "* ]] && continue
  before=$($R x xdotool search --onlyvisible --name . 2>/dev/null | sort)
  $R cmd "$c"
  id=
  for i in $(seq 40); do sleep 0.25
    for w in $($R x xdotool search --onlyvisible --name . 2>/dev/null | sort); do
      grep -qx "$w" <<<"$before" || { id=$w; }
    done
    [ -n "$id" ] && break
  done
  [ -z "$id" ] && { echo "$n: NO WINDOW"; continue; }
  sleep 1.5
  # newest top-level client
  title=$($R x xdotool getwindowname $id)
  f=$($R x xprop -id $id _NET_FRAME_EXTENTS 2>/dev/null)
  act=$($R x xprop -id $id _NET_WM_ALLOWED_ACTIONS 2>/dev/null | sed 's/.*= //;s/_NET_WM_ACTION_//g')
  typ=$($R x xprop -id $id _NET_WM_WINDOW_TYPE 2>/dev/null | sed 's/.*= //;s/_NET_WM_WINDOW_TYPE_//g')
  mwm=$($R x xprop -id $id _MOTIF_WM_HINTS 2>/dev/null | sed 's/.*= //')
  pro=$($R x xprop -id $id WM_PROTOCOLS 2>/dev/null | grep -o CONTEXT_HELP)
  eval $($R x xdotool getwindowgeometry --shell $id)
  set -- $(echo "$f" | grep -o '[0-9]*'); L=${1:-0}; Rr=${2:-0}; Tp=${3:-0}; B=${4:-0}
  $R x import -window root -crop $((WIDTH+L+Rr))x$((HEIGHT+Tp+B))+$((X-L))+$((Y-Tp)) +repage "$OUT/$n.png"
  echo "$n: '$title' type=[$typ] mwm=[$mwm] proto=[$pro] actions=[$act]"
  $R x xdotool windowkill $id 2>/dev/null
  sleep 0.5
done
