#!/bin/bash
# restart the harness browser with the current files, print its console output
D="$(dirname "$0")"; python3 "$D/mkcfg.py" /tmp/paneless-scratch/inetcpl/paneless.cfg $BASE_CFG; cat "$D/testhook.js" >> /tmp/paneless-scratch/inetcpl/paneless.cfg; export TMO=30; "$D/run.sh" ffstop; j=$("$D/run.sh" ff "$@"); sleep ${WAIT:-8}
"$D/run.sh" ex "grep -a \"CFGERR\\|paneless\\|JavaScript error\" -A3 /tmp/t/$j.out | grep -av \"getActivePolicies\|NetworkError\|services.settings\|^--\|  Stack\|Message:\" | tail -${LINES_:-30}"; echo "$j" > /tmp/paneless-scratch/inetcpl/j
