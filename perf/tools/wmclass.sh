#!/bin/bash
# every program with a window: WM_CLASS + title + exit status on SIGTERM must be the same before and after. usage: wmclass.sh BEFORE AFTER
S=/tmp/paneless-scratch; export NAME=wc LAYER=$1; R="$(dirname "$0")/run.sh"; D=$S/perf/run-$NAME
export EXTRA_BINDS="--ro-bind $1 /tmp/layers/before --ro-bind $2 /tmp/layers/after"
$R start >/dev/null; $R cmd 'exec xfsettingsd'; sleep 1.5; export DISPLAY=$(cat $D/display)
while read -r l; do
  for v in before after; do
    base=$(xprop -root _NET_CLIENT_LIST | grep -oE '0x[0-9a-f]+' | sort)
    $R cmd "GTK3_MODULES=\$PF_MODS timeout 4 /tmp/pf/layerrun $v $l > /tmp/t/out.$v 2>&1; echo \$? > /tmp/t/rc.$v"
    for i in $(seq 35); do sleep 0.1; new=$(comm -13 <(echo "$base") <(xprop -root _NET_CLIENT_LIST | grep -oE '0x[0-9a-f]+' | sort) | tail -1); [ -n "$new" ] && break; done
    sleep 0.3; [ -n "$new" ] && r=$(xprop -id $new WM_CLASS WM_NAME 2>/dev/null | cut -d= -f2 | paste -sd'|') || r="no window"
    [ -n "$SHOTS" ] && [ -n "$new" ] && import -window $new "$SHOTS/$(echo $l | tr ' /' '__')-$v.png" 2>/dev/null
    sleep 3.6; e=$(grep -iE "Traceback|Error|error:" $D/out.$v | grep -v "Theme parsing\|dconf" | head -2 | cut -c1-120 | paste -sd';')
    eval "res_$v=\"\$r rc=\$(cat $D/rc.$v) \$e\""
  done
  [ "$res_before" = "$res_after" ] && echo "same  $l:$res_after" || { echo "DIFF  $l"; echo "   before $res_before"; echo "   after  $res_after"; }
done
$R stop
