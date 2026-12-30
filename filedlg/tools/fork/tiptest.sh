#!/bin/bash
# tiptest.sh SCALE -> $T/tip3-$SCALE.png and $T/tip4-$SCALE.png (GTK3 / GTK4 tooltip, hovered)
cd "$(dirname "$0")/../.."
S=/tmp/paneless-scratch; T=$S/fdt-balloon; SC=${1:-1}
tools/fork/mktheme.sh >/dev/null
export NAME=balloon RES=$((800*SC))x$((400*SC)) EXTRA_BINDS="--ro-bind $S/fdt-theme/themes /usr/share/themes"
tools/run.sh start $SC >/dev/null
for v in 3 4; do
  tools/run.sh cmd "TIPCSS=\"$TIPCSS\" GSK_RENDERER=${GSKR:-gl} python3 /tmp/fd/tools/fork/tip$v.py"; sleep 3
  tools/run.sh x xdotool search --name "^tip$v\$" windowmove %@ $((200*SC)) $((100*SC)); sleep 0.7
  tools/run.sh x xdotool mousemove $((280*SC)) $((150*SC)); sleep 0.3
  tools/run.sh x xdotool mousemove $((282*SC)) $((152*SC)); sleep 1.5
  tools/run.sh shot $T/tip$v-$SC.png
  tools/run.sh x xdotool search --name "^tip$v\$" windowkill %@ 2>/dev/null; sleep 0.5
done
tools/run.sh stop
