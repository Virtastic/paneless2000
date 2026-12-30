#!/bin/bash
# restart the harness with the current popups/ files and the usual helpers: cycle.sh [scale] [helper ...]
cd "$(dirname "$0")"; sc=${1:-1}; shift; ./run.sh stop >/dev/null 2>&1; [ -n "$NOLAYER" ] || ./mklayer.sh >/dev/null; ./run.sh start $sc
./run.sh bg 'exec python3 /tmp/k/mock_system.py' >/dev/null; sleep 1
for h in "$@"; do case $h in tap) c='python3 /tmp/k/notetap.py >/tmp/t/notes.log';; balloon) c=/usr/local/lib/paneless/filedlg/paneless-balloon;;
  tray) c='paneless-tray';; xfpm) c='xfce4-power-manager --no-daemon --debug >/tmp/t/xfpm.log 2>&1';; *) c=$h;; esac; ./run.sh bg "exec $c"; sleep 1.5; done
