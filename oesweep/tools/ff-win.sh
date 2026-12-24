#!/bin/bash
# user report: Internet Explorer minimized, restored: painted again? X closes it? also maximized. ff-win.sh <outdir> <tag>
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; O=$1; T=$2; mkdir -p "$O"; export APP=ff; R="$FD/tools/run.sh"; x() { "$R" x xdotool "$@"; }
geo() { "$R" js 'const w=[...Services.wm.getEnumerator("navigator:browser")]; return w.map(m=>[m.screenX,m.screenY,m.outerWidth,m.outerHeight,m.devicePixelRatio,m.windowState].join(" ")).join("|")'; }
"$R" js 'const m=[...Services.wm.getEnumerator("navigator:browser")][0]; m.moveTo(20,10); m.resizeTo(800,600); await nav("http://example.com/", m); return 1' >/dev/null; sleep 0.5
W=$(x search --onlyvisible --name "Microsoft Internet Explorer" | tail -1); echo "window $W, $(geo)"
for st in normal max; do
  [ $st = max ] && { "$R" js '[...Services.wm.getEnumerator("navigator:browser")][0].maximize()' >/dev/null; sleep 1; }
  "$R" shot "$O/win-$T-$st-before.png"; x windowminimize $W; sleep 1.2; "$R" shot "$O/win-$T-$st-min.png"; echo "$st minimized: visible windows $(x search --onlyvisible --name 'Microsoft Internet Explorer' 2>/dev/null | wc -l), state $(geo)"
  x windowactivate $W; sleep 1.2; "$R" shot "$O/win-$T-$st-after.png"
  echo "$st before/after different pixels: $(magick compare -metric AE "$O/win-$T-$st-before.png" "$O/win-$T-$st-after.png" null: 2>&1)"
done
# click the X of the maximized window (top right)
"$R" js 'const m=[...Services.wm.getEnumerator("navigator:browser")][0]; return 1' >/dev/null; G=($(geo | tr '|' ' ')); D=${G[4]%.*}; X=$(( (${G[0]} + ${G[2]}) * D - 11 * D )); Y=$(( ${G[1]} * D + 11 * D )); echo "click X at $X,$Y (${G[*]})"; x mousemove $X $Y click 1; sleep 2.5
echo "after X: windows $(x search --onlyvisible --name 'Microsoft Internet Explorer' 2>/dev/null | wc -l), processes $("$R" sh 'pgrep -fc firefox-bin' 2>/dev/null)"; "$R" shot "$O/win-$T-closed.png"
