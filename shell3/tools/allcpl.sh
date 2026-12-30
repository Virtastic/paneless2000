#!/bin/bash
# allcpl.sh [filter]: open every Control Panel / Administrative Tools item in the running harness and print title + window class
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; O=/tmp/paneless-scratch/sh3; export DISPLAY=$(cat $O/t-s3/display); mkdir -p $O/cplshots
wins() { xdotool search --onlyvisible --name '.' 2>/dev/null | sort; }
: > $O/t-s3/list.txt; "$FD/tools/run.sh" cmd 'for d in "Control Panel" "Administrative Tools"; do for f in "/usr/share/paneless/$d"/*.desktop "/usr/share/paneless/$d"/.[a-z]*.desktop; do [ -f "$f" ] && echo "$(basename "$f")|$(grep -m1 ^Exec= "$f" | cut -d= -f2-)"; done; done > /tmp/t/list.txt; echo end >> /tmp/t/list.txt'
for i in $(seq 20); do grep -q '^end' $O/t-s3/list.txt && break; sleep .3; done
while IFS='|' read -r n ex <&3; do
  [ "$n" = end ] && break; [[ -n "$1" && ! "$n" =~ $1 ]] && continue
  b=$(wins); "$FD/tools/run.sh" cmd "$ex" </dev/null
  for i in $(seq 24); do sleep .5; w=$(comm -13 <(echo "$b") <(wins)); [ -n "$w" ] && break; done; sleep 1; w=$(comm -13 <(echo "$b") <(wins))
  l=; for x in $w; do l="$l [$(xdotool getwindowname $x) : $(xprop -id $x WM_CLASS 2>/dev/null | sed 's/.*= //')]"; done
  echo "$n | $ex |${l:- NO WINDOW}"
  "$FD/tools/run.sh" shot "$O/cplshots/${n%.desktop}.png" </dev/null >/dev/null
  for x in $w; do xdotool windowclose $x 2>/dev/null; done; sleep .5
done 3< $O/t-s3/list.txt
