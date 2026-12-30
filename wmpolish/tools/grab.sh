#!/bin/bash
# grab.sh OUTDIR [scale]: framed grabs of Run, Display Properties, Notepad, a Calculator-like fixed
# window and the test dialog, with the marco in $MB (default: wmpolish build) and themes in $TH.
# PATCHED=1 (helpbtn app patches) is always on, as in the current tree.
H="$(cd "$(dirname "$0")/../../helpbtn/tools" && pwd)"; D="$(cd "$(dirname "$0")" && pwd)"
S=/tmp/paneless-scratch
export NAME=${NAME:-wmg} PATCHED=1
OUT=$1; SC=${2:-1}; mkdir -p "$OUT"
"$H/run.sh" start $SC >/dev/null
cp "$D/win.py" $S/hb-$NAME/
g() { # name title command
  "$H/run.sh" cmd "$3"
  for i in $(seq 50); do "$H/run.sh" x xdotool search --onlyvisible --name "$2" >/dev/null 2>&1 && break; sleep 0.2; done
  sleep 1.5
  "$H/run.sh" x xdotool search --onlyvisible --name "$2" windowactivate --sync >/dev/null 2>&1; sleep 0.5
  "$H/run.sh" x xdotool mousemove 5 5; sleep 0.3
  "$H/run.sh" win "$2" "$OUT/$1.png"
  echo "$1 $("$H/run.sh" geom "$2")"
  "$H/run.sh" x xdotool search --onlyvisible --name "$2" windowkill >/dev/null 2>&1; sleep 0.5
}
g run '^Run$' paneless-run
g display 'Display Properties' 'paneless-cpl2 display'
g notepad 'Notepad' paneless-notepad
g calc 'Calculator' 'python3 /tmp/t/win.py fixed'
g dlg 'Display Properties' 'python3 /tmp/t/win.py dlg'
g normal 'Notepad' 'python3 /tmp/t/win.py normal'
pgrep -f "hb-$NAME/" >/dev/null && echo "marco log warnings: $(grep -ci 'warn\|critical' $S/hb-$NAME/marco.log)"
"$H/run.sh" stop
