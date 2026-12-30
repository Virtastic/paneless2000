#!/bin/bash
# balloontest.sh SCALE [extra notify-send args...] -> $T/balloon-$SCALE.png
cd "$(dirname "$0")/../.."
S=/tmp/paneless-scratch; T=$S/fdt-balloon; SC=${1:-1}; shift
tools/fork/mktheme.sh >/dev/null
export NAME=balloon RES=$((800*SC))x$((600*SC)) EXTRA_BINDS="--ro-bind $S/fdt-theme/themes /usr/share/themes"
tools/run.sh start $SC >/dev/null
tools/run.sh cmd "python3 /tmp/fd/tools/fork/fake_taskbar.py"; sleep 2
tools/run.sh cmd "PANELESS_BALLOON_CLOSE=${CLOSE:-0} /usr/local/lib/paneless/filedlg/paneless-balloon"; sleep 1.5
ARGS=${BARGS:-"-i dialog-information 'Low Battery' 'Your battery is getting low. You may want to change to a fully charged battery.'"}
tools/run.sh cmd "notify-send $ARGS"; sleep 2
tools/run.sh shot $T/balloon-$SC.png
[ -n "$KEEP" ] || tools/run.sh stop
