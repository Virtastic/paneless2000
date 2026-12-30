#!/bin/bash
# Start the resident set of a PANELESS login inside the harness (NAME, LAYER as for run.sh), optionally leaving some out.
# usage: session.sh [extra env for our programs, e.g. PANELESS_NET_MOCK=1]
R="$(dirname "${BASH_SOURCE[0]}")/run.sh"
$R x xrandr --output screen --primary 2>/dev/null
$R cmd 'exec xfsettingsd'; sleep 1; $R cmd 'exec xfce4-panel >/tmp/t/panel.log 2>&1'; sleep 1; $R cmd 'exec xfdesktop >/tmp/t/xfd.log 2>&1'; sleep 2
for c in paneless-startmenu paneless-tray paneless-nettray paneless-screensaver-lockd ${BALLOON-/usr/local/lib/paneless/filedlg/paneless-balloon} paneless-session-sounds nm-applet $EXTRA; do
  $R cmd "exec env $* $c"; sleep 0.7
done
