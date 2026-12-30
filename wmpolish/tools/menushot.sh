#!/bin/bash
# menushot.sh KIND OUT.png [scale] [how=key|click]: start the helpbtn harness with $MB marco, open the
# wmpolish test window KIND (tools/win.py), open its window menu (Alt+Space, or a click on the
# title-bar icon), grab the screen.  Leaves the harness running (NAME=${NAME:-wm1}).
H="$(cd "$(dirname "$0")/../../helpbtn/tools" && pwd)"; D="$(cd "$(dirname "$0")" && pwd)"
S=/tmp/paneless-scratch
export NAME=${NAME:-wm1}
KIND=$1; OUT=$2; SC=${3:-1}; HOW=${4:-key}
"$H/run.sh" start $SC >/dev/null
cp "$D/win.py" $S/hb-$NAME/
"$H/run.sh" cmd "python3 /tmp/t/win.py $KIND"
T=$(python3 - "$KIND" <<'P'
import sys; print({'normal':'Notepad','fixed':'Calculator','dlg':'Display Properties','rdlg':'Resizable Dialog'}[sys.argv[1]])
P
)
for i in $(seq 30); do "$H/run.sh" x xdotool search --onlyvisible --name "$T" >/dev/null 2>&1 && break; sleep 0.2; done
sleep 1
"$H/run.sh" x xdotool search --onlyvisible --name "$T" windowactivate --sync >/dev/null 2>&1
sleep 0.3
if [ "$HOW" = click ]; then
  read X Y W Hh L R Tp B < <("$H/run.sh" geom "$T")
  "$H/run.sh" x xdotool mousemove $((X+8*SC)) $((Y-Tp+12*SC)) click 1
else
  "$H/run.sh" x xdotool key alt+space
fi
sleep 1
"$H/run.sh" shot "$OUT"
"$H/run.sh" geom "$T"
pgrep -f "hb-$NAME/" >/dev/null; grep -c "CRITICAL\|segfault" $S/hb-$NAME/marco.log
