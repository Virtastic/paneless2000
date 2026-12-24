#!/bin/bash
# dlg.sh "<ment2k-filedlg args>"  : (re)launch the helper inside the harness; output in $T/out.txt
cd "$(dirname "$0")/.."
tools/run.sh cmd "[ -f /tmp/t/dlg.pid ] && kill \$(cat /tmp/t/dlg.pid) 2>/dev/null; sleep 0.3; $PRE /usr/local/lib/ment2k/filedlg/ment2k-filedlg $1 > /tmp/t/out.txt 2>/tmp/t/err.txt & echo \$! > /tmp/t/dlg.pid"
sleep ${WAIT:-3}
