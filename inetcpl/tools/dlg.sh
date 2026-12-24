#!/bin/bash
# open the dialog in the harness: dlg.sh [args]; closes the one opened before
D="$(dirname "$0")"; export TMO=15
"$D/run.sh" ex '[ -f /tmp/t/dlg.pid ] && kill $(cat /tmp/t/dlg.pid) 2>/dev/null; true'
"$D/run.sh" bg "$DLGENV ment2k-inetcpl $* & echo \$! > /tmp/t/dlg.pid; wait" > /tmp/ment2k-scratch/inetcpl/dj; sleep ${WAIT:-2.5}
