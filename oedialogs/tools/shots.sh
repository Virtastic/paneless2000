#!/bin/bash
# shots.sh <out prefix> <steps file>: each line "name|arguments of t-addr.js" -> one picture per line, dialogs closed in between
export DISPLAY=$(cat /var/tmp/paneless-oedialogs/run-dlg/display); cd "$(dirname "$0")"
while IFS='|' read -r n a; do [ -n "$n" ] || continue; eval "set -- $a"; echo "$n: $(./run.sh jsf t-addr.js "$@" 2>&1 | tr -d '\n' | cut -c1-200)"; [ "$n" = - ] || import -window root "$OUT$n.png"; done
