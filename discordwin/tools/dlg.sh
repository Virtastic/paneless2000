#!/bin/bash
# one of the program's own boxes in the harness: tools/dlg.sh OUT.png "WINDOW TITLE" CMD [QUERY-JSON]
cd "$(dirname "${BASH_SOURCE[0]}")/.."; T=/tmp/paneless-scratch/dcw/run-${NAME:-disc}; O=$1; W=$2; shift 2
printf '%s' "$2" > $T/q.json; python3 tools/mar.py chrome -e 'return Services.appinfo.processID' > $T/ffpid
tools/run.sh bg "exec /usr/bin/python3 -I /usr/lib/paneless/discord/discord_dialogs.py $1 --query \"\$(cat /tmp/t/q.json)\" --parent \$(cat /tmp/t/ffpid 2>/dev/null || echo 0)" > $T/dlg.out.name; sleep ${SLEEP:-1.8}
tools/run.sh win "$W" "$O"
